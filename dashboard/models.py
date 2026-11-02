from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.db.models.signals import post_save
from django.dispatch import receiver
import uuid
from datetime import timedelta

# An organization's membership covers at most this many people, its admin included.
MAX_ORGANIZATION_MEMBERS = 3

class Sector(models.Model):
    """
    A group of membership types an organization picks from at sign-up
    (e.g. Public Sector, Private Sector, NGOs), managed in the admin.
    """
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, help_text="Shown under the sector choice at sign-up.")
    is_active = models.BooleanField(default=True, help_text="Inactive sectors aren't offered at sign-up.")
    display_order = models.PositiveIntegerField(default=0, help_text="Lower numbers are listed first.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['display_order', 'name']
        verbose_name = "Sector"
        verbose_name_plural = "Sectors"

    def __str__(self):
        return self.name


class MembershipType(models.Model):
    """
    An option within a sector (e.g. Private Sector -> Medium Scale), managed in
    the admin. Each type sets the fees its organizations pay.
    """
    sector = models.ForeignKey(
        Sector, on_delete=models.PROTECT, related_name='membership_types',
        help_text="The sector this option is listed under at sign-up."
    )
    name = models.CharField(max_length=100)
    requires_details = models.BooleanField(
        default=False,
        help_text="Ask the organization to specify (for an 'Other' option)."
    )
    code = models.SlugField(
        max_length=30, unique=True,
        help_text="Short identifier used in payment references, e.g. 'sme'. Filled in from the name if left blank."
    )
    description = models.TextField(blank=True, help_text="Shown to organizations choosing a membership type at sign-up.")
    registration_fee = models.DecimalField(max_digits=12, decimal_places=2, help_text="One-time registration fee in Naira")
    annual_dues = models.DecimalField(max_digits=12, decimal_places=2, help_text="Yearly dues (Jan 1 - Dec 31) in Naira")
    is_active = models.BooleanField(
        default=True,
        help_text="Inactive types can't be chosen at sign-up. Organizations already on one keep it."
    )
    display_order = models.PositiveIntegerField(default=0, help_text="Lower numbers are listed first.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['sector__display_order', 'display_order', 'name']
        unique_together = ['sector', 'name']
        verbose_name = "Membership Type"
        verbose_name_plural = "Membership Types"

    def __str__(self):
        return f"{self.sector.name} — {self.name}"

    def save(self, *args, **kwargs):
        if not self.code:
            from django.utils.text import slugify
            base = slugify(self.name)[:26] or slugify(self.sector.name)[:26] or 'type'
            code, n = base, 2
            while MembershipType.objects.filter(code=code).exclude(pk=self.pk).exists():
                code = f"{base}-{n}"
                n += 1
            self.code = code
        super().save(*args, **kwargs)

    def fee_for(self, payment_type):
        """The fee for 'registration' or 'annual_dues'."""
        return self.registration_fee if payment_type == 'registration' else self.annual_dues


class APIConfiguration(models.Model):
    """Store API configuration and tokens"""
    name = models.CharField(max_length=100, unique=True, default="EiA MELIA API")
    token = models.CharField(max_length=255, help_text="API Token for EiA MELIA API")
    base_url = models.URLField(default="https://my.eia.cgiar.org/api/v1/melia")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.name} - {'Active' if self.is_active else 'Inactive'}"

class PartnerOrganization(models.Model):
    """Partner organizations that participate in AKILIMO program"""

    # Status choices for approval workflow
    STATUS_PENDING = 'pending'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'

    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending Approval'),
        (STATUS_APPROVED, 'Approved'),
        (STATUS_REJECTED, 'Rejected'),
    ]

    name = models.CharField(max_length=200, unique=True, help_text="Organization name")
    code = models.CharField(max_length=50, unique=True, help_text="Organization code/abbreviation")
    description = models.TextField(blank=True, help_text="Organization description")

    # Approval workflow fields
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_APPROVED,
        help_text="Approval status of the organization"
    )
    requested_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='requested_organizations',
        help_text="User who requested this organization"
    )
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approved_organizations',
        help_text="Admin who approved/rejected this organization"
    )
    approved_at = models.DateTimeField(null=True, blank=True, help_text="When the organization was approved/rejected")
    rejection_reason = models.TextField(blank=True, help_text="Reason for rejection (if applicable)")

    # Contact information
    contact_person = models.CharField(max_length=100, blank=True)
    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=20, blank=True)
    website = models.URLField(blank=True)

    # Visual branding
    logo = models.ImageField(upload_to='partner_logos/', blank=True, null=True, help_text="Partner organization logo")

    # Featured status
    is_featured = models.BooleanField(default=False, help_text="Display on homepage as featured partner")
    feature_order = models.PositiveIntegerField(default=0, help_text="Order in featured partners section (0=not featured)")

    # Success story
    success_story = models.TextField(blank=True, help_text="Success story or achievement highlight")

    # ── Public partner page ─────────────────────────────────────────────────
    slug = models.SlugField(
        max_length=220, unique=True, blank=True,
        help_text="URL for the public partner page (auto-generated from the name)"
    )
    about = models.TextField(
        blank=True,
        help_text="Full description of the organization shown on its public page"
    )
    mission = models.TextField(blank=True, help_text="Mission statement")
    areas_of_work = models.TextField(
        blank=True,
        help_text="One area of work per line, e.g. 'Cassava agronomy'"
    )
    cover_image = models.ImageField(
        upload_to='partners/covers/', blank=True, null=True,
        help_text="Wide banner image for the public partner page"
    )
    facebook_url = models.URLField(blank=True)
    twitter_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)
    has_public_page = models.BooleanField(
        default=True,
        help_text="Show this organization's own page on the public website"
    )

    # Location information
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, default="Nigeria")

    # Organization metadata
    organization_type = models.CharField(max_length=100, blank=True, help_text="NGO, Government, Private, etc.")
    membership_category = models.ForeignKey(
        MembershipType,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='organizations',
        verbose_name='Membership type',
        help_text="Sets the registration fee and annual dues this organization pays. "
                  "Organizations without a type are legacy records billed per person."
    )
    sector_details = models.CharField(
        max_length=200, blank=True,
        help_text="What the organization entered when its membership type asks to specify (e.g. 'Other')."
    )
    established_date = models.DateField(null=True, blank=True)

    # Program participation
    is_active = models.BooleanField(default=True)
    joined_program_date = models.DateTimeField(auto_now_add=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['name']
        verbose_name = "Partner Organization"
        verbose_name_plural = "Partner Organizations"
    
    def __str__(self):
        return f"{self.name} ({self.code})"

    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify
            base = slugify(self.name)[:200] or slugify(self.code) or 'partner'
            slug, n = base, 2
            while PartnerOrganization.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('website:partner_detail', kwargs={'slug': self.slug})

    def get_areas_of_work_list(self):
        return [line.strip() for line in self.areas_of_work.split('\n') if line.strip()]

    @property
    def is_approved(self):
        """Check if organization is approved"""
        return self.status == self.STATUS_APPROVED

    @property
    def is_pending(self):
        """Check if organization is pending approval"""
        return self.status == self.STATUS_PENDING

    @property
    def status_badge(self):
        """Get HTML badge for status display in admin"""
        colors = {
            self.STATUS_PENDING: 'warning',
            self.STATUS_APPROVED: 'success',
            self.STATUS_REJECTED: 'danger',
        }
        color = colors.get(self.status, 'secondary')
        return f'<span class="badge bg-{color}">{self.get_status_display()}</span>'

    @property
    def total_farmers(self):
        """Get total number of farmers associated with this partner"""
        return AkilimoParticipant.objects.filter(partner__icontains=self.name).count()
    
    @property
    def total_events(self):
        """Get total number of events organized by this partner"""
        return AkilimoParticipant.objects.filter(partner__icontains=self.name).values('event_date', 'event_venue').distinct().count()

    @property
    def has_membership_category(self):
        """Organizations with a category are billed as one organization membership."""
        return self.membership_category_id is not None

    def member_profiles(self):
        """Profiles of the active people who belong to this organization."""
        return self.userprofile_set.filter(user__is_active=True).select_related('user')

    @property
    def seats_left(self):
        return max(MAX_ORGANIZATION_MEMBERS - self.member_profiles().count(), 0)

class PartnerService(models.Model):
    """A service or offering listed on a partner's public page."""
    partner = models.ForeignKey(
        'PartnerOrganization', on_delete=models.CASCADE, related_name='services'
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    icon = models.CharField(
        max_length=50, blank=True,
        help_text="Bootstrap Icons class, e.g. 'bi-tree' (optional)"
    )
    order = models.PositiveIntegerField(default=0, help_text="Display order (0 = first)")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order', 'title']
        verbose_name = "Partner Service"
        verbose_name_plural = "Partner Services"

    def __str__(self):
        return f"{self.partner.name} — {self.title}"

    @property
    def icon_class(self):
        return self.icon or 'bi-check-circle'


class PartnerGalleryImage(models.Model):
    """A photo of work done, shown in the gallery on a partner's public page."""
    partner = models.ForeignKey(
        'PartnerOrganization', on_delete=models.CASCADE, related_name='gallery_images'
    )
    image = models.ImageField(upload_to='partners/gallery/')
    caption = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    taken_on = models.DateField(null=True, blank=True, help_text="When the photo was taken")
    location = models.CharField(max_length=200, blank=True, help_text="Where the work took place")
    order = models.PositiveIntegerField(default=0, help_text="Display order (0 = first)")
    is_active = models.BooleanField(default=True)
    uploaded_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='partner_gallery_uploads'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', '-created_at']
        verbose_name = "Partner Gallery Image"
        verbose_name_plural = "Partner Gallery Images"

    def __str__(self):
        return f"{self.partner.name} — {self.caption or 'Untitled'}"


class UserProfile(models.Model):
    """Extended user profile for partner organization users"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    
    # Partner association
    partner_organization = models.ForeignKey(PartnerOrganization, on_delete=models.CASCADE, null=True, blank=True)
    partner_name = models.CharField(max_length=200, blank=True, help_text="Partner organization name from registration")
    
    # Personal information
    phone_number = models.CharField(max_length=20, blank=True)
    position = models.CharField(max_length=100, blank=True, help_text="Job title/position in organization")
    department = models.CharField(max_length=100, blank=True)
    profile_photo = models.ImageField(upload_to='profiles/', blank=True, null=True, help_text="Profile photo for ID card")
    
    # Profile status
    is_partner_admin = models.BooleanField(
        default=False,
        help_text="Can edit this partner organization's public page (about, services, gallery)."
    )
    is_partner_verified = models.BooleanField(default=False, help_text="Has partner organization been verified?")
    profile_completed = models.BooleanField(default=False)
    profile_completion_date = models.DateTimeField(null=True, blank=True)
    
    # Preferences
    email_notifications = models.BooleanField(default=True)
    dashboard_preferences = models.JSONField(default=dict, blank=True, help_text="User dashboard preferences")
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['user__last_name', 'user__first_name']
    
    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} - {self.partner_organization or 'No Partner'}"
    
    def save(self, *args, **kwargs):
        # Check if profile is completed based on essential fields
        was_completed = self.profile_completed
        
        # Core profile completion criteria
        has_basic_info = bool(self.user.first_name and self.user.last_name and self.user.email)
        has_contact = bool(self.phone_number)
        has_position = bool(self.position)
        has_partner = bool(self.partner_organization or self.partner_name)
        
        # Profile is completed if all essential fields are filled
        self.profile_completed = has_basic_info and has_contact and has_position and has_partner
        
        # Set completion date when profile becomes completed for the first time
        if self.profile_completed and not was_completed:
            self.profile_completion_date = timezone.now()
        elif not self.profile_completed and was_completed:
            # If profile becomes incomplete, clear the completion date
            self.profile_completion_date = None
        
        super().save(*args, **kwargs)
    
    @property
    def completion_percentage(self):
        """Calculate profile completion percentage"""
        total_fields = 6  # Basic info (3) + contact + position + partner
        completed_fields = 0
        
        # Basic info (first name, last name, email)
        if self.user.first_name and self.user.last_name and self.user.email:
            completed_fields += 3
        
        # Contact info
        if self.phone_number:
            completed_fields += 1
            
        # Position
        if self.position:
            completed_fields += 1
            
        # Partner info
        if self.partner_organization or self.partner_name:
            completed_fields += 1
            
        return int((completed_fields / total_fields) * 100)
    
    @property
    def profile_status_text(self):
        """Get human-readable profile status"""
        if self.profile_completed:
            return "Complete"
        else:
            percentage = self.completion_percentage
            if percentage >= 80:
                return "Almost Complete"
            elif percentage >= 50:
                return "In Progress"
            else:
                return "Incomplete"
    
    @property
    def partner_status_text(self):
        """Get human-readable partner verification status"""
        if self.is_partner_verified:
            return "Verified"
        elif self.partner_organization:
            return "Pending Verification"
        else:
            return "No Partner Organization"
    
    @property
    def missing_fields(self):
        """Get list of missing required fields"""
        missing = []
        
        if not (self.user.first_name and self.user.last_name):
            missing.append("Full Name")
        if not self.user.email:
            missing.append("Email")
        if not self.phone_number:
            missing.append("Phone Number")
        if not self.position:
            missing.append("Position/Title")
        if not (self.partner_organization or self.partner_name):
            missing.append("Partner Organization")
            
        return missing
    
    @property
    def can_view_partner_data(self):
        """Check if user can view partner-specific data"""
        return self.is_partner_verified and self.partner_organization
    
    @property
    def accessible_farmers(self):
        """Get farmers accessible to this user"""
        if not self.can_view_partner_data:
            return AkilimoParticipant.objects.none()
        
        return AkilimoParticipant.objects.filter(
            partner__icontains=self.partner_organization.name
        )

@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """Create UserProfile when User is created"""
    del sender, kwargs  # Unused parameters
    if created:
        UserProfile.objects.create(user=instance)

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    """Save UserProfile when User is saved"""
    del sender, kwargs  # Unused parameters
    if hasattr(instance, 'profile'):
        instance.profile.save()

class AkilimoParticipant(models.Model):
    """Updated model based on actual EiA MELIA API data structure"""
    
    # Primary identification
    external_id = models.BigIntegerField(unique=True, help_text="ID from EiA MELIA API")
    source_id = models.CharField(max_length=100, null=True, blank=True)
    
    # Use case information
    usecase = models.CharField(max_length=50, default="AKILIMO")
    usecase_ref_id = models.CharField(max_length=50, null=True, blank=True)
    usecase_stage = models.CharField(max_length=50, null=True, blank=True)
    country = models.CharField(max_length=50, null=True, blank=True)
    
    # Event information
    event_date = models.DateField(null=True, blank=True)
    event_year = models.IntegerField(null=True, blank=True)
    event_month = models.IntegerField(null=True, blank=True)
    event_type = models.CharField(max_length=100, null=True, blank=True)
    event_format = models.CharField(max_length=50, null=True, blank=True)
    event_city = models.CharField(max_length=500, null=True, blank=True)
    event_venue = models.CharField(max_length=500, null=True, blank=True)
    event_geopoint = models.CharField(max_length=100, null=True, blank=True, help_text="GPS coordinates")
    
    # Participant/Farmer details
    farmer_first_name = models.CharField(max_length=100, null=True, blank=True)
    farmer_surname = models.CharField(max_length=100, null=True, blank=True)
    farmer_gender = models.CharField(max_length=20, null=True, blank=True)
    farmer_age = models.CharField(max_length=10, null=True, blank=True)
    age_category = models.CharField(max_length=20, null=True, blank=True)
    farmer_phone_no = models.CharField(max_length=20, null=True, blank=True)
    farmer_own_phone = models.CharField(max_length=10, null=True, blank=True)
    farmer_organization = models.CharField(max_length=200, null=True, blank=True)
    farmer_position = models.CharField(max_length=100, null=True, blank=True)
    farmer_relationship = models.CharField(max_length=100, null=True, blank=True)
    participants_type = models.CharField(max_length=50, null=True, blank=True)
    
    # Geographic information
    admin_level1 = models.CharField(max_length=100, null=True, blank=True, help_text="State/Region")
    admin_level2 = models.CharField(max_length=100, null=True, blank=True, help_text="LGA/District")
    
    # Organization/Partner information
    partner = models.CharField(max_length=100, null=True, blank=True)
    org_first_name = models.CharField(max_length=100, null=True, blank=True)
    org_surname = models.CharField(max_length=100, null=True, blank=True)
    org_phone_no = models.CharField(max_length=20, null=True, blank=True)
    
    # Technical/Agricultural information
    crop = models.CharField(max_length=50, null=True, blank=True)
    thematic_area = models.TextField(null=True, blank=True)
    thematic_area_overall = models.TextField(null=True, blank=True)
    
    # Data source tracking
    data_source = models.CharField(max_length=100, null=True, blank=True)
    source_submitted_on = models.DateTimeField(null=True, blank=True)
    api_created_on = models.DateTimeField(null=True, blank=True, help_text="Created timestamp from API")
    
    # Metadata
    raw_data = models.JSONField(default=dict, help_text="Complete raw data from API")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['country', 'admin_level1']),
            models.Index(fields=['event_date']),
            models.Index(fields=['farmer_gender']),
            models.Index(fields=['partner']),
            models.Index(fields=['country', 'partner']),
            models.Index(fields=['event_type']),
            models.Index(fields=['age_category']),
        ]
    
    def __str__(self):
        name = f"{self.farmer_first_name} {self.farmer_surname}".strip()
        return f"{name or f'Participant {self.external_id}'} - {self.admin_level1 or 'Unknown'}"
    
    @property
    def full_name(self):
        """Return farmer's full name"""
        return f"{self.farmer_first_name or ''} {self.farmer_surname or ''}".strip()
    
    @property
    def location_display(self):
        """Return formatted location"""
        parts = [self.event_city, self.admin_level2, self.admin_level1, self.country]
        return ", ".join([p for p in parts if p])
    
    @property
    def coordinates(self):
        """Extract latitude and longitude from geopoint"""
        if self.event_geopoint:
            try:
                coords = self.event_geopoint.strip().split()
                if len(coords) >= 2:
                    return {
                        'latitude': float(coords[0]),
                        'longitude': float(coords[1])
                    }
            except (ValueError, IndexError):
                pass
        return None

class DashboardMetrics(models.Model):
    """Store computed dashboard metrics"""
    metric_type = models.CharField(max_length=50)
    metric_name = models.CharField(max_length=100)
    metric_value = models.JSONField()
    
    # Time period
    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)
    
    # Metadata
    computed_at = models.DateTimeField(auto_now_add=True)
    is_current = models.BooleanField(default=True)
    
    class Meta:
        unique_together = ['metric_type', 'metric_name', 'period_start', 'period_end']
        ordering = ['-computed_at']
    
    def __str__(self):
        return f"{self.metric_type} - {self.metric_name}"

class DataSyncLog(models.Model):
    """Log data synchronization activities"""
    STATUS_CHOICES = [
        ('started', 'Started'),
        ('success', 'Success'),
        ('failed', 'Failed'),
        ('partial', 'Partial Success'),
    ]
    
    sync_type = models.CharField(max_length=50, default="akilimo_participants")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    records_processed = models.IntegerField(default=0)
    records_created = models.IntegerField(default=0)
    records_updated = models.IntegerField(default=0)
    
    # Error details
    error_message = models.TextField(null=True, blank=True)
    error_details = models.JSONField(default=dict)
    
    # Timing
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    duration_seconds = models.FloatField(null=True, blank=True)
    
    # User who initiated the sync
    initiated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    
    class Meta:
        ordering = ['-started_at']
    
    def __str__(self):
        return f"{self.sync_type} sync - {self.status} ({self.started_at})"
    
    def mark_completed(self, status='success', error_message=None):
        """Mark sync as completed"""
        self.completed_at = timezone.now()
        self.status = status
        if error_message:
            self.error_message = error_message
        
        if self.started_at and self.completed_at:
            duration = self.completed_at - self.started_at
            self.duration_seconds = duration.total_seconds()
        
        self.save()

# Keep the old model for backwards compatibility during migration
class ParticipantRecord(models.Model):
    """Legacy model - will be migrated to AkilimoParticipant"""
    external_id = models.CharField(max_length=100, unique=True, help_text="ID from external API")
    usecase = models.CharField(max_length=50, default="akilimo")
    
    # Participant details
    gender = models.CharField(max_length=20, null=True, blank=True)
    age_group = models.CharField(max_length=50, null=True, blank=True)
    location = models.CharField(max_length=200, null=True, blank=True)
    state = models.CharField(max_length=100, null=True, blank=True)
    lga = models.CharField(max_length=100, null=True, blank=True, help_text="Local Government Area")
    
    # Training/Event details
    event_type = models.CharField(max_length=100, null=True, blank=True)
    training_date = models.DateField(null=True, blank=True)
    facilitator = models.CharField(max_length=200, null=True, blank=True)
    
    # Cassava production details
    farm_size = models.FloatField(null=True, blank=True, help_text="Farm size in hectares")
    previous_yield = models.FloatField(null=True, blank=True, help_text="Previous yield in tons/hectare")
    expected_yield = models.FloatField(null=True, blank=True, help_text="Expected yield after recommendations")
    
    # Metadata
    raw_data = models.JSONField(default=dict, help_text="Raw data from API")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Legacy Participant {self.external_id} - {self.location}"


class MembershipPricing(models.Model):
    """Membership pricing configuration"""
    # Organization fees live on MembershipType; these rows are the per-person rates
    # that legacy individual members still renew at.
    MEMBERSHIP_TYPES = [
        ('individual', 'Individual Membership (legacy)'),
        ('organization', 'Partner Organization Membership (legacy)'),
    ]

    PAYMENT_TYPE_CHOICES = [
        ('registration', 'New Registration Fee'),
        ('annual_dues', 'Annual Membership Dues'),
    ]

    membership_type = models.CharField(max_length=20, choices=MEMBERSHIP_TYPES)
    payment_type = models.CharField(
        max_length=20,
        choices=PAYMENT_TYPE_CHOICES,
        default='registration',
        help_text="Type of payment: registration fee or annual dues"
    )
    price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Price in Naira")
    description = models.TextField(blank=True, help_text="Additional information about this pricing tier")
    is_active = models.BooleanField(default=True, help_text="Is this pricing tier currently active?")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Membership Pricing"
        verbose_name_plural = "Membership Pricing"
        unique_together = ['membership_type', 'payment_type']
        ordering = ['payment_type', 'membership_type']

    def __str__(self):
        return f"{self.get_payment_type_display()} - {self.get_membership_type_display()} - NGN {self.price:,.2f}"


class Membership(models.Model):
    """Membership subscription model for AKILIMO Nigeria Association"""
    MEMBERSHIP_TYPES = [
        ('individual', 'Individual Membership'),
        ('organization', 'Partner Organization Membership'),
    ]

    STATUS_CHOICES = [
        ('active', 'Active'),
        ('expired', 'Expired'),
        ('cancelled', 'Cancelled'),
        ('pending', 'Pending Payment'),
    ]

    # Membership identification
    membership_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    member = models.OneToOneField(User, on_delete=models.CASCADE, related_name='membership')

    # Membership details
    membership_type = models.CharField(max_length=20, choices=MEMBERSHIP_TYPES, default='individual')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    # Registration payment tracking
    registration_paid = models.BooleanField(default=False, help_text="Has the registration fee been paid?")
    registration_payment_date = models.DateTimeField(null=True, blank=True)

    # Free membership tracking (granted while the site runs in Free registration mode)
    is_free_membership = models.BooleanField(
        default=False,
        help_text="Membership was granted free of charge (no payment was made)."
    )
    free_membership_granted_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When the free membership was last granted or renewed."
    )

    # Annual dues subscription tracking
    subscription_start_date = models.DateField(null=True, blank=True, help_text="Start of current subscription period (Jan 1)")
    subscription_end_date = models.DateField(null=True, blank=True, help_text="End of current subscription period (Dec 31)")
    subscription_year = models.IntegerField(null=True, blank=True, help_text="Current subscription year (e.g., 2025)")
    last_annual_dues_payment_date = models.DateTimeField(null=True, blank=True)
    annual_dues_paid_for_year = models.IntegerField(null=True, blank=True, help_text="Year for which annual dues were last paid")

    # Subscription period (legacy fields - kept for backward compatibility)
    start_date = models.DateTimeField(default=timezone.now)
    end_date = models.DateTimeField(null=True, blank=True)

    # Access control
    has_platform_access = models.BooleanField(default=False, help_text="Can access dashboard and platform features")
    can_download_certificate = models.BooleanField(default=False, help_text="Can download membership certificate")
    can_download_id_card = models.BooleanField(default=False, help_text="Can download membership ID card")
    access_suspended = models.BooleanField(default=False, help_text="Is access temporarily suspended?")
    access_suspended_reason = models.TextField(blank=True, help_text="Reason for access suspension")

    # Certificate and ID card
    certificate_generated = models.BooleanField(default=False)
    id_card_generated = models.BooleanField(default=False)
    certificate_number = models.CharField(max_length=20, unique=True, blank=True)

    # QR Code for verification
    qr_code = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = "Membership"
        verbose_name_plural = "Memberships"
    
    def __str__(self):
        return f"{self.member.get_full_name()} - {self.get_membership_type_display()} ({self.status})"
    
    def save(self, *args, **kwargs):
        # Generate certificate number if not exists
        if not self.certificate_number:
            self.certificate_number = f"ANA-{timezone.now().year}-{str(self.membership_id)[:8].upper()}"

        # Set end date to 1 year from start date for all memberships (legacy support)
        if not self.end_date:
            self.end_date = self.start_date + timedelta(days=365)

        # Update access permissions based on subscription status
        self.update_access_permissions()

        super().save(*args, **kwargs)

    def update_access_permissions(self):
        """Update access permissions based on payment status"""
        from datetime import date

        current_year = timezone.now().year
        current_date = date.today()

        # Check if annual dues are paid for current year and subscription is active
        if (self.annual_dues_paid_for_year == current_year and
            self.subscription_start_date and
            self.subscription_end_date and
            self.subscription_start_date <= current_date <= self.subscription_end_date and
            not self.access_suspended):

            self.has_platform_access = True
            self.can_download_certificate = True
            self.can_download_id_card = True
        else:
            self.has_platform_access = False
            self.can_download_certificate = False
            self.can_download_id_card = False

    @property
    def has_active_subscription(self):
        """Check if user has active annual dues subscription for current year"""
        from datetime import date

        if not self.subscription_end_date or not self.subscription_start_date or not self.annual_dues_paid_for_year:
            return False

        current_year = timezone.now().year
        current_date = date.today()

        # Check if paid for current year and within subscription period
        return (self.annual_dues_paid_for_year == current_year and
                self.subscription_start_date <= current_date <= self.subscription_end_date and
                not self.access_suspended)

    @property
    def subscription_status_text(self):
        """Get human-readable subscription status"""
        if self.access_suspended:
            return "Suspended"
        elif self.has_active_subscription:
            return "Active"
        elif self.annual_dues_paid_for_year:
            return "Expired"
        else:
            return "No Active Subscription"

    @property
    def registration_stage(self):
        """Where this registration has got to, for the staff registration portal."""
        if self.access_suspended:
            return {'label': 'Suspended', 'color': 'danger'}
        if not self.registration_paid:
            return {'label': 'Registration fee due', 'color': 'warning text-dark'}
        if self.annual_dues_paid_for_year != timezone.now().year:
            return {'label': 'Annual dues due', 'color': 'warning text-dark'}
        return {'label': 'Active', 'color': 'success'}

    @property
    def days_until_expiry(self):
        """Calculate days until subscription expires"""
        from datetime import date

        if not self.subscription_end_date:
            return None

        current_date = date.today()
        if current_date > self.subscription_end_date:
            return 0

        return (self.subscription_end_date - current_date).days

    @property
    def needs_renewal(self):
        """Check if membership needs renewal (expires in 60 days or less)"""
        if not self.subscription_end_date:
            return True

        days_left = self.days_until_expiry
        return days_left is not None and days_left <= 60

    @property
    def is_active(self):
        """Check if membership is currently active (legacy compatibility)"""
        return self.has_active_subscription

    @property
    def is_expired(self):
        """Check if membership has expired (legacy compatibility)"""
        from datetime import date

        if not self.subscription_end_date:
            return True

        return date.today() > self.subscription_end_date

    @property
    def days_remaining(self):
        """Calculate days remaining in membership (legacy compatibility)"""
        return self.days_until_expiry or 0

    @property
    def verification_url(self):
        """Generate verification URL for QR code"""
        from django.urls import reverse
        return reverse('dashboard:verify_membership', kwargs={'qr_code': self.qr_code})


class Payment(models.Model):
    """Payment tracking for membership subscriptions"""
    PAYMENT_STATUS = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('successful', 'Successful'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
        ('refunded', 'Refunded'),
    ]

    PAYMENT_METHODS = [
        ('paystack', 'Paystack'),
        ('bank_transfer', 'Bank Transfer'),
        ('card', 'Card Payment'),
        ('ussd', 'USSD'),
        ('mobile_money', 'Mobile Money'),
    ]

    PAYMENT_PURPOSE_CHOICES = [
        ('registration', 'New Registration Fee'),
        ('annual_dues', 'Annual Membership Dues'),
    ]

    # Payment identification
    payment_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    membership = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name='payments')

    # Payment details
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default='NGN')
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS, default='paystack')
    status = models.CharField(max_length=20, choices=PAYMENT_STATUS, default='pending')

    # Payment purpose tracking
    payment_purpose = models.CharField(
        max_length=20,
        choices=PAYMENT_PURPOSE_CHOICES,
        default='registration',
        help_text="Purpose of this payment"
    )
    subscription_year = models.IntegerField(
        null=True,
        blank=True,
        help_text="Year for which annual dues are being paid (for annual_dues payments)"
    )

    # Gateway integration
    paystack_reference = models.CharField(max_length=100, blank=True, null=True)
    paystack_access_code = models.CharField(max_length=100, blank=True, null=True)
    gateway_response = models.JSONField(default=dict, blank=True)

    # Transaction details
    description = models.CharField(max_length=255, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    receipt_email_sent_at = models.DateTimeField(
        null=True, blank=True,
        help_text="When the payer was emailed their receipt (set once, so it is only sent once)."
    )

    # Staff review, for payments settled or closed from the registration portal
    reviewed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_payments',
        help_text="Staff member who approved or closed this payment."
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True, help_text="Proof of payment, or why the payment was closed.")

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = "Payment"
        verbose_name_plural = "Payments"
    
    def __str__(self):
        return f"Payment {self.payment_id} - {self.membership.member.get_full_name()} - ₦{self.amount} ({self.status})"
    
    def save(self, *args, **kwargs):
        # receipt_email_sent_at is only ever set by a queryset update (see emails.send_payment_emails).
        # Leave it out of ordinary saves so a stale copy of the payment can't clear it.
        if not self._state.adding and kwargs.get('update_fields') is None:
            kwargs['update_fields'] = [
                f.name for f in self._meta.concrete_fields
                if not f.primary_key and f.name != 'receipt_email_sent_at'
            ]
        super().save(*args, **kwargs)

    @property
    def is_successful(self):
        """Check if payment was successful"""
        return self.status == 'successful'
    
    @property
    def formatted_amount(self):
        """Return formatted amount with currency"""
        return f"₦{self.amount:,.2f}"

    def is_covered_by_gateway(self, data):
        """Paystack reports the amount in kobo; it must cover what we charged."""
        return (
            data.get('currency', 'NGN') == self.currency
            and int(data.get('amount') or 0) >= int(self.amount * 100)
        )


@receiver(post_save, sender=User)
def create_user_membership(sender, instance, created, **kwargs):
    """Create basic membership when User is created"""
    if created:
        Membership.objects.get_or_create(
            member=instance,
            defaults={
                'membership_type': 'individual',
                'status': 'pending'
            }
        )


class ANANigeriaPartner(models.Model):
    """
    Nigeria-specific ANA partner organisations imported from the official
    AKILIMO Nigeria Association partners list.  Each row in the spreadsheet
    becomes one record here.  A nullable FK to PartnerOrganization keeps all
    existing participant / dashboard data linked.
    """

    # ── Basic info ──────────────────────────────────────────────────────────
    country = models.CharField(max_length=10, default='NG')
    organization = models.CharField(max_length=300, unique=True)
    contact_person = models.CharField(max_length=200, blank=True)
    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=100, blank=True)

    # ── Category flags: Agro-input Supplier ─────────────────────────────────
    is_fertilizer_company = models.BooleanField(default=False)
    is_agrochemical_supplier = models.BooleanField(default=False)
    is_seed_dealer = models.BooleanField(default=False)

    # ── Category flags: Development Org / Production Training Service ────────
    is_ngo = models.BooleanField(default=False)
    is_private_extension = models.BooleanField(default=False)
    is_national_extension_govt = models.BooleanField(default=False)
    is_farmer_association = models.BooleanField(default=False)

    # ── Category flags: Marketing and Processing Industry ────────────────────
    is_aggregator_buyer = models.BooleanField(default=False)
    is_industrial_flour_mill = models.BooleanField(default=False)
    is_starch_factory = models.BooleanField(default=False)
    is_local_processing_enterprise = models.BooleanField(default=False)

    # ── Category flags: Digital Advisory Company ─────────────────────────────
    is_social_enterprise = models.BooleanField(default=False)
    is_govt_advisory_service = models.BooleanField(default=False)

    # ── Category flags: Credit Provider ─────────────────────────────────────
    is_microcredit_institution = models.BooleanField(default=False)
    is_bank = models.BooleanField(default=False)
    is_cooperative_lending = models.BooleanField(default=False)

    # ── Category flags: Government ───────────────────────────────────────────
    is_research_institute = models.BooleanField(default=False)
    is_university = models.BooleanField(default=False)

    # ── Status fields from spreadsheet ──────────────────────────────────────
    is_uploading_data = models.BooleanField(
        default=False,
        help_text="Partner is actively uploading data to the AKILIMO platform"
    )
    is_integrated_akilimo = models.BooleanField(
        default=False,
        help_text="Partner has fully integrated the AKILIMO advisory service"
    )

    # ── Link to existing PartnerOrganization (optional) ──────────────────────
    partner_organization = models.OneToOneField(
        'PartnerOrganization',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ana_nigeria_partner',
        help_text="Linked PartnerOrganization record (auto-matched by name)"
    )

    # ── Metadata ─────────────────────────────────────────────────────────────
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['organization']
        verbose_name = "ANA Nigeria Partner"
        verbose_name_plural = "ANA Nigeria Partners"

    def __str__(self):
        return self.organization

    @property
    def category_labels(self):
        """Return a human-readable list of category tags for this partner."""
        mapping = {
            'Fertilizer Company': self.is_fertilizer_company,
            'Agrochemical Supplier': self.is_agrochemical_supplier,
            'Seed Dealer': self.is_seed_dealer,
            'NGO': self.is_ngo,
            'Private Extension': self.is_private_extension,
            'National Extension (Govt)': self.is_national_extension_govt,
            'Farmer Association': self.is_farmer_association,
            'Aggregator / Buyer': self.is_aggregator_buyer,
            'Industrial Flour Mill': self.is_industrial_flour_mill,
            'Starch Factory': self.is_starch_factory,
            'Local Processing Enterprise': self.is_local_processing_enterprise,
            'Social Enterprise': self.is_social_enterprise,
            'Govt Advisory Service': self.is_govt_advisory_service,
            'Microcredit Institution': self.is_microcredit_institution,
            'Bank': self.is_bank,
            'Cooperative Lending': self.is_cooperative_lending,
            'Research Institute': self.is_research_institute,
            'University': self.is_university,
        }
        return [label for label, active in mapping.items() if active]

    @property
    def primary_category(self):
        """Return the broadest category label for display."""
        if any([self.is_fertilizer_company, self.is_agrochemical_supplier, self.is_seed_dealer]):
            return "Agro-input Supplier"
        if any([self.is_ngo, self.is_private_extension, self.is_national_extension_govt, self.is_farmer_association]):
            return "Development Organization"
        if any([self.is_aggregator_buyer, self.is_industrial_flour_mill, self.is_starch_factory, self.is_local_processing_enterprise]):
            return "Marketing & Processing"
        if any([self.is_social_enterprise, self.is_govt_advisory_service]):
            return "Digital Advisory"
        if any([self.is_microcredit_institution, self.is_bank, self.is_cooperative_lending]):
            return "Credit Provider"
        if any([self.is_research_institute, self.is_university]):
            return "Government / Research"
        return "Other"