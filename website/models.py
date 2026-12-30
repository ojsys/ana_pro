import os
from io import BytesIO

from PIL import Image, ImageOps
from django.core.files.base import ContentFile
from django.db import models
from django.contrib.auth.models import User
from ckeditor.fields import RichTextField
from django.urls import reverse
from django.utils.text import slugify
from django.utils import timezone
from dashboard.models import PartnerOrganization


class Page(models.Model):
    """Static pages like About, Services, etc."""
    title = models.CharField(max_length=200, help_text="Page title")
    slug = models.SlugField(unique=True, help_text="URL slug (auto-generated from title)")
    content = models.TextField(help_text="Main page content")
    meta_description = models.CharField(
        max_length=160, 
        blank=True,
        help_text="SEO meta description (max 160 characters)"
    )
    meta_keywords = models.CharField(
        max_length=200, 
        blank=True,
        help_text="SEO keywords, comma separated"
    )
    featured_image = models.ImageField(
        upload_to='pages/', 
        blank=True, 
        null=True,
        help_text="Featured image for the page"
    )
    is_published = models.BooleanField(default=True, help_text="Is this page published?")
    show_in_menu = models.BooleanField(default=False, help_text="Show in main navigation?")
    menu_order = models.IntegerField(default=0, help_text="Order in menu (0 = first)")
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    
    class Meta:
        ordering = ['menu_order', 'title']
        verbose_name = "Page"
        verbose_name_plural = "Pages"
    
    def __str__(self):
        return self.title
    
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)
    
    def get_absolute_url(self):
        return reverse('website:page', kwargs={'slug': self.slug})


class NewsArticle(models.Model):
    """News articles and blog posts"""
    CATEGORY_CHOICES = [
        ('news', 'News'),
        ('events', 'Events'),
        ('success_stories', 'Success Stories'),
        ('announcements', 'Announcements'),
        ('research', 'Research'),
        ('training', 'Training'),
    ]
    
    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, blank=True)
    excerpt = models.TextField(max_length=300, help_text="Brief excerpt for listings")
    content = RichTextField(help_text="Full article content with rich text formatting")
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='news')
    featured_image = models.ImageField(upload_to='news/', blank=True, null=True)
    
    # Publishing
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    published_date = models.DateTimeField(default=timezone.now)
    is_published = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False, help_text="Feature on homepage?")
    
    # SEO
    meta_description = models.CharField(max_length=160, blank=True)
    meta_keywords = models.CharField(max_length=200, blank=True)
    
    # Engagement
    views_count = models.PositiveIntegerField(default=0)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-published_date']
        verbose_name = "News Article"
        verbose_name_plural = "News Articles"
    
    def __str__(self):
        return self.title
    
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)
    
    def get_absolute_url(self):
        return reverse('website:news_detail', kwargs={'slug': self.slug})


class HomePageSection(models.Model):
    """Configurable homepage sections"""
    SECTION_TYPES = [
        ('hero', 'Hero Banner'),
        ('about', 'About Section'),
        ('services', 'Services'),
        ('statistics', 'Statistics'),
        ('partners', 'Partners'),
        ('testimonials', 'Testimonials'),
        ('news', 'Latest News'),
        ('contact', 'Contact Info'),
        ('custom', 'Custom Content'),
    ]
    
    section_type = models.CharField(max_length=20, choices=SECTION_TYPES)
    title = models.CharField(max_length=200, blank=True)
    subtitle = models.CharField(max_length=300, blank=True)
    content = models.TextField(blank=True, help_text="Section content")
    image = models.ImageField(upload_to='homepage/', blank=True, null=True)
    button_text = models.CharField(max_length=50, blank=True)
    button_url = models.URLField(blank=True)
    background_color = models.CharField(max_length=7, default="#ffffff", help_text="Hex color code")
    
    # Display
    order = models.IntegerField(default=0, help_text="Display order (0 = first)")
    is_active = models.BooleanField(default=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['order']
        verbose_name = "Homepage Section"
        verbose_name_plural = "Homepage Sections"
    
    def __str__(self):
        return f"{self.get_section_type_display()} - {self.title}"


class TeamMember(models.Model):
    """Team and leadership profiles"""
    CATEGORY_CHOICES = [
        ('bot', 'Board of Trustees'),
        ('exco', 'Executive Committee'),
        ('staff', 'Staff'),
        ('advisory', 'Advisory Board'),
        ('regional', 'Regional Coordinators'),
    ]
    
    name = models.CharField(max_length=100)
    position = models.CharField(max_length=100)
    category = models.CharField(
        max_length=20, 
        choices=CATEGORY_CHOICES, 
        default='staff',
        help_text="Team category for grouping"
    )
    bio = models.TextField(help_text="Biography and background")
    photo = models.ImageField(upload_to='team/', blank=True, null=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    
    # Social links
    linkedin_url = models.URLField(blank=True)
    twitter_url = models.URLField(blank=True)
    
    # Display
    order = models.IntegerField(default=0, help_text="Display order")
    is_active = models.BooleanField(default=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['category', 'order', 'name']
        verbose_name = "Team Member"
        verbose_name_plural = "Team Members"
    
    def __str__(self):
        return f"{self.name} - {self.position} ({self.get_category_display()})"


class PartnerShowcase(models.Model):
    """Partner organization highlights for website"""
    partner = models.ForeignKey(
        PartnerOrganization, 
        on_delete=models.CASCADE,
        help_text="Link to partner organization"
    )
    description = models.TextField(
        help_text="Description of partnership and achievements"
    )
    logo = models.ImageField(
        upload_to='partners/', 
        blank=True, 
        null=True,
        help_text="Partner organization logo"
    )
    website_url = models.URLField(blank=True, help_text="Partner website")
    success_story = models.TextField(
        blank=True,
        help_text="Success story or case study"
    )
    
    # Display settings
    is_featured = models.BooleanField(
        default=False, 
        help_text="Feature on homepage?"
    )
    display_order = models.IntegerField(
        default=0, 
        help_text="Display order (0 = first)"
    )
    is_active = models.BooleanField(default=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['display_order', 'partner__name']
        verbose_name = "Partner Showcase"
        verbose_name_plural = "Partner Showcases"
    
    def __str__(self):
        return f"{self.partner.name} - Showcase"


class Testimonial(models.Model):
    """Success stories and testimonials"""
    name = models.CharField(max_length=100, help_text="Person's name")
    position = models.CharField(max_length=100, blank=True, help_text="Job title or role")
    organization = models.CharField(max_length=100, blank=True)
    content = models.TextField(help_text="Testimonial content")
    photo = models.ImageField(upload_to='testimonials/', blank=True, null=True)
    
    # Classification
    testimonial_type = models.CharField(
        max_length=20,
        choices=[
            ('farmer', 'Farmer'),
            ('partner', 'Partner Organization'),
            ('staff', 'Staff Member'),
            ('researcher', 'Researcher'),
            ('other', 'Other'),
        ],
        default='farmer'
    )
    
    # Display
    is_featured = models.BooleanField(default=False, help_text="Feature on homepage?")
    rating = models.IntegerField(
        choices=[(i, i) for i in range(1, 6)], 
        default=5,
        help_text="Rating out of 5 stars"
    )
    order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['order', '-created_at']
        verbose_name = "Testimonial"
        verbose_name_plural = "Testimonials"
    
    def __str__(self):
        return f"{self.name} - {self.organization}"


class FAQ(models.Model):
    """Frequently Asked Questions"""
    CATEGORY_CHOICES = [
        ('general', 'General'),
        ('programs', 'Programs & Services'),
        ('partnerships', 'Partnerships'),
        ('technical', 'Technical Support'),
        ('registration', 'Registration'),
        ('dashboard', 'Dashboard'),
    ]
    
    question = models.CharField(max_length=300)
    answer = models.TextField()
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='general')
    
    # Display
    order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    
    # Engagement
    helpful_count = models.PositiveIntegerField(default=0, help_text="How many found this helpful")
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['category', 'order']
        verbose_name = "FAQ"
        verbose_name_plural = "FAQs"
    
    def __str__(self):
        return f"{self.question[:50]}..."


class ContactInfo(models.Model):
    """Contact details and office locations"""
    office_name = models.CharField(max_length=100, help_text="Office or location name")
    address = models.TextField(help_text="Full address")
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20, blank=True)
    country = models.CharField(max_length=100, default="Nigeria")
    
    # Contact details
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    fax = models.CharField(max_length=20, blank=True)
    
    # Hours
    hours = models.TextField(
        blank=True,
        help_text="Operating hours (e.g., Mon-Fri: 9:00 AM - 5:00 PM)"
    )
    
    # Map integration
    latitude = models.DecimalField(
        max_digits=10, 
        decimal_places=8, 
        blank=True, 
        null=True,
        help_text="Latitude for map display"
    )
    longitude = models.DecimalField(
        max_digits=11, 
        decimal_places=8, 
        blank=True, 
        null=True,
        help_text="Longitude for map display"
    )
    
    # Display
    is_primary = models.BooleanField(default=False, help_text="Primary contact location?")
    order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['order', 'office_name']
        verbose_name = "Contact Information"
        verbose_name_plural = "Contact Information"
    
    def __str__(self):
        return f"{self.office_name} - {self.city}"


class Statistic(models.Model):
    """Site statistics for homepage display"""
    label = models.CharField(max_length=100, help_text="Statistic label (e.g., 'Active Farmers')")
    value = models.CharField(max_length=20, help_text="Statistic value (e.g., '500+', '25')")
    icon = models.CharField(
        max_length=50, 
        blank=True,
        help_text="Bootstrap icon class (e.g., 'bi-people', 'bi-geo-alt')"
    )
    description = models.CharField(
        max_length=200, 
        blank=True,
        help_text="Optional description or additional context"
    )
    
    # Display
    order = models.IntegerField(default=0, help_text="Display order (0 = first)")
    is_active = models.BooleanField(default=True)
    show_on_homepage = models.BooleanField(default=True, help_text="Display on homepage?")
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['order', 'label']
        verbose_name = "Statistic"
        verbose_name_plural = "Statistics"
    
    def __str__(self):
        return f"{self.value} {self.label}"


class SiteSettings(models.Model):
    """Global site settings"""
    site_title = models.CharField(max_length=100, default="AKILIMO Nigeria Association")
    site_tagline = models.CharField(
        max_length=200, 
        default="Advancing Cassava Production Through Innovation"
    )
    site_description = models.TextField(
        default="AKILIMO Nigeria Association promotes sustainable cassava production and agricultural innovation across Nigeria."
    )

    # Registration / Membership Settings
    REGISTRATION_MODE_FREE = 'free'
    REGISTRATION_MODE_PAID = 'paid'
    REGISTRATION_MODE_CHOICES = [
        (REGISTRATION_MODE_FREE, 'Free - membership is granted immediately, no payment required'),
        (REGISTRATION_MODE_PAID, 'Paid - registration fee and annual dues must be paid'),
    ]

    registration_mode = models.CharField(
        max_length=10,
        choices=REGISTRATION_MODE_CHOICES,
        default=REGISTRATION_MODE_PAID,
        verbose_name="Registration Mode",
        help_text=(
            "Free: new sign-ups get an active membership straight away (use this to grow the "
            "member base). Paid: registration fees and annual dues are enforced before members "
            "can access the platform."
        )
    )
    free_membership_banner = models.CharField(
        max_length=255,
        blank=True,
        default="Membership is currently free - enjoy full access to the platform.",
        verbose_name="Free Membership Message",
        help_text="Message shown to members while registration mode is Free. Leave blank to hide it."
    )

    # Contact
    primary_email = models.EmailField(blank=True)
    primary_phone = models.CharField(max_length=20, blank=True)
    
    # Social media
    facebook_url = models.URLField(blank=True)
    twitter_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)
    youtube_url = models.URLField(blank=True)
    
    # SEO
    google_analytics_id = models.CharField(max_length=20, blank=True)
    meta_keywords = models.CharField(max_length=200, blank=True)

    # Footer Settings
    footer_copyright_text = models.CharField(
        max_length=200,
        default="All rights reserved.",
        verbose_name="Footer Copyright Text",
        help_text="Copyright text (year will be added automatically). Example: 'All rights reserved.'"
    )
    footer_tagline = models.CharField(
        max_length=200,
        default="Built with love for Nigerian Farmers",
        verbose_name="Footer Tagline",
        help_text="Tagline shown in footer. Example: 'Built with love for Nigerian Farmers' or 'Made with Love for Farmers'"
    )

    # Images
    logo = models.ImageField(upload_to='site/', blank=True, null=True)
    favicon = models.ImageField(upload_to='site/', blank=True, null=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Site Settings"
        verbose_name_plural = "Site Settings"
    
    def __str__(self):
        return self.site_title
    
    def save(self, *args, **kwargs):
        # Ensure only one instance exists
        if not self.pk and SiteSettings.objects.exists():
            self.pk = SiteSettings.objects.first().pk
        super().save(*args, **kwargs)

    @property
    def is_free_registration(self):
        """True when registration / membership is currently free."""
        return self.registration_mode == self.REGISTRATION_MODE_FREE

    @property
    def bypass_payment_requirements(self):
        """Backward-compatible alias for the retired boolean toggle."""
        return self.is_free_registration


class HeroSlide(models.Model):
    """Hero slider slides for homepage"""
    title = models.CharField(max_length=200, help_text="Main slide title")
    subtitle = models.CharField(max_length=300, blank=True, help_text="Slide subtitle")
    description = models.TextField(blank=True, help_text="Slide description text")
    background_image = models.ImageField(
        upload_to='hero_slides/',
        blank=True,
        null=True,
        help_text="Background image for the slide"
    )
    background_color = models.CharField(
        max_length=50,
        default="linear-gradient(135deg, #1C4523 0%, #4CAF50 100%)",
        help_text="CSS background color or gradient"
    )

    # Buttons
    button_1_text = models.CharField(max_length=50, blank=True, help_text="First button text")
    button_1_url = models.CharField(max_length=200, blank=True, help_text="First button URL")
    button_1_icon = models.CharField(max_length=50, blank=True, help_text="Bootstrap icon class")

    button_2_text = models.CharField(max_length=50, blank=True, help_text="Second button text")
    button_2_url = models.CharField(max_length=200, blank=True, help_text="Second button URL")
    button_2_icon = models.CharField(max_length=50, blank=True, help_text="Bootstrap icon class")

    # Display
    order = models.IntegerField(default=0, help_text="Slide order (0 = first)")
    is_active = models.BooleanField(default=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order']
        verbose_name = "Hero Slide"
        verbose_name_plural = "Hero Slides"

    def __str__(self):
        return self.title


class MissionVision(models.Model):
    """Mission and Vision statements"""
    mission_title = models.CharField(max_length=100, default="Our Mission")
    mission_content = models.TextField(
        help_text="Mission statement content",
        default="To promote and scale the use of AKILIMO's evidence-based agronomic advisory services across Nigeria."
    )
    mission_icon = models.CharField(
        max_length=50,
        default="bi-crosshair",
        help_text="Bootstrap icon class for mission"
    )

    vision_title = models.CharField(max_length=100, default="Our Vision")
    vision_content = models.TextField(
        help_text="Vision statement content",
        default="A thriving agricultural sector in Nigeria where every smallholder farmer has access to data-driven decision support tools."
    )
    vision_icon = models.CharField(
        max_length=50,
        default="bi-lightbulb",
        help_text="Bootstrap icon class for vision"
    )

    is_active = models.BooleanField(default=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Mission & Vision"
        verbose_name_plural = "Mission & Vision"

    def __str__(self):
        return "Mission & Vision Statements"

    def save(self, *args, **kwargs):
        # Ensure only one instance exists
        if not self.pk and MissionVision.objects.exists():
            self.pk = MissionVision.objects.first().pk
        super().save(*args, **kwargs)


class OperationalPillar(models.Model):
    """AKILIMO's Four Operational Pillars"""
    title = models.CharField(max_length=100, help_text="Pillar title")
    description = models.TextField(help_text="Pillar description")
    icon = models.CharField(
        max_length=50,
        help_text="Bootstrap icon class (e.g., 'bi-clipboard-data')"
    )

    # Display
    order = models.IntegerField(default=0, help_text="Display order (0 = first)")
    is_active = models.BooleanField(default=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order']
        verbose_name = "Operational Pillar"
        verbose_name_plural = "Operational Pillars"

    def __str__(self):
        return self.title


class PlatformFeature(models.Model):
    """AKILIMO Platform Features"""
    title = models.CharField(max_length=100, help_text="Feature title")
    description = models.TextField(help_text="Feature description")
    icon = models.CharField(
        max_length=50,
        blank=True,
        help_text="Bootstrap icon class (e.g., 'bi-check-circle-fill')"
    )

    # Display
    order = models.IntegerField(default=0, help_text="Display order (0 = first)")
    is_active = models.BooleanField(default=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order']
        verbose_name = "Platform Feature"
        verbose_name_plural = "Platform Features"

    def __str__(self):
        return self.title


class TrainingProgram(models.Model):
    """Training Programs and Capacity Building"""
    title = models.CharField(max_length=100, help_text="Program title")
    description = models.TextField(help_text="Program description")
    icon = models.CharField(
        max_length=50,
        help_text="Bootstrap icon class (e.g., 'bi-people-fill')"
    )

    # Display
    order = models.IntegerField(default=0, help_text="Display order (0 = first)")
    is_active = models.BooleanField(default=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order']
        verbose_name = "Training Program"
        verbose_name_plural = "Training Programs"

    def __str__(self):
        return self.title


class SupportTeam(models.Model):
    """AKILIMO Support Teams (Content, Tech, Business)"""
    name = models.CharField(max_length=100, help_text="Team name (e.g., 'CONTENT Team')")
    description = models.TextField(blank=True, help_text="Brief team description")
    icon = models.CharField(
        max_length=50,
        help_text="Bootstrap icon class (e.g., 'bi-file-text')"
    )
    responsibilities = models.TextField(
        help_text="Team responsibilities (one per line)",
        blank=True
    )

    # Display
    order = models.IntegerField(default=0, help_text="Display order (0 = first)")
    is_active = models.BooleanField(default=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order']
        verbose_name = "Support Team"
        verbose_name_plural = "Support Teams"

    def __str__(self):
        return self.name

    def get_responsibilities_list(self):
        """Return responsibilities as a list"""
        if self.responsibilities:
            return [r.strip() for r in self.responsibilities.split('\n') if r.strip()]
        return []


class CallToAction(models.Model):
    """Call to Action sections"""
    PLACEMENT_CHOICES = [
        ('home', 'Home Page'),
        ('about', 'About Page'),
        ('programs', 'Programs Page'),
        ('news', 'News Detail'),
        ('page', 'Page Detail'),
        ('partners', 'Partners Page'),
        ('all', 'All Pages'),
    ]

    title = models.CharField(max_length=200, help_text="CTA heading")
    description = models.TextField(help_text="CTA description text")

    button_1_text = models.CharField(max_length=50, help_text="First button text")
    button_1_url = models.CharField(max_length=200, help_text="First button URL")
    button_1_icon = models.CharField(max_length=50, blank=True, help_text="Bootstrap icon class")

    button_2_text = models.CharField(max_length=50, blank=True, help_text="Second button text")
    button_2_url = models.CharField(max_length=200, blank=True, help_text="Second button URL")
    button_2_icon = models.CharField(max_length=50, blank=True, help_text="Bootstrap icon class")

    background_style = models.CharField(
        max_length=200,
        default="background: linear-gradient(135deg, var(--primary-accent), var(--dark-accent));",
        help_text="CSS background style"
    )

    placement = models.CharField(
        max_length=20,
        choices=PLACEMENT_CHOICES,
        default='all',
        help_text="Where to display this CTA"
    )

    is_active = models.BooleanField(default=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Call to Action"
        verbose_name_plural = "Call to Actions"

    def __str__(self):
        return f"{self.title} ({self.get_placement_display()})"


class PageContent(models.Model):
    """Editable page content sections"""
    PAGE_CHOICES = [
        ('home_hero', 'Home - Hero Section'),
        ('home_about', 'Home - About Section'),
        ('about_hero', 'About - Hero Section'),
        ('about_highlights', 'About - Key Highlights'),
        ('about_org_structure', 'About - Organizational Structure'),
        ('programs_hero', 'Programs - Hero Section'),
        ('programs_platform', 'Programs - Platform Description'),
        ('partners_hero', 'Partners - Hero Section'),
    ]

    page_section = models.CharField(
        max_length=50,
        choices=PAGE_CHOICES,
        unique=True,
        help_text="Page section identifier"
    )
    title = models.CharField(max_length=200, blank=True, help_text="Section title")
    subtitle = models.CharField(max_length=300, blank=True, help_text="Section subtitle")
    content = models.TextField(blank=True, help_text="Section content")

    # Additional fields for flexibility
    badge_text = models.CharField(max_length=100, blank=True, help_text="Badge or label text")
    highlight_1 = models.CharField(max_length=100, blank=True)
    highlight_2 = models.CharField(max_length=100, blank=True)
    highlight_3 = models.CharField(max_length=100, blank=True)

    is_active = models.BooleanField(default=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Page Content"
        verbose_name_plural = "Page Contents"

    def __str__(self):
        return f"{self.get_page_section_display()}"


class GalleryImage(models.Model):
    """
    The site-wide photo gallery.

    One upload feeds every gallery: the collage on the homepage, the collage on
    the conference pages and the full gallery page.
    """
    CATEGORY_CHOICES = [
        ('opening', 'Opening & delegates'),
        ('sessions', 'Presentations & panels'),
        ('innovation', 'Innovation & exhibitions'),
        ('awards', 'Awards & recognition'),
        ('partnership', 'Partnership Marketplace'),
        ('networking', 'Networking & community'),
        ('field', 'Training & field work'),
    ]

    # Phone and camera originals are far larger than any screen needs, so
    # uploads are capped at MAX_SIZE and collages load the THUMB_SIZE copy.
    MAX_SIZE = (2000, 2000)
    THUMB_SIZE = (900, 900)

    title = models.CharField(max_length=200, help_text="Image title or caption")
    image = models.ImageField(
        upload_to='gallery/',
        help_text="Appears on the homepage, the conference pages and the full gallery. "
                  "Large photos are resized automatically."
    )
    category = models.CharField(
        max_length=20, choices=CATEGORY_CHOICES, blank=True,
        help_text="Used for the filter buttons on the full gallery page"
    )
    description = models.TextField(blank=True, help_text="Optional description")
    order = models.PositiveIntegerField(
        default=0,
        help_text="Display order (0 = first). The first 20 appear in the homepage and conference collages."
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # Filled in automatically whenever a new file is uploaded.
    thumbnail = models.ImageField(upload_to='gallery/thumbs/', blank=True, editable=False)
    width = models.PositiveIntegerField(null=True, blank=True, editable=False)
    height = models.PositiveIntegerField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ['order', '-created_at']
        verbose_name = "Gallery Image"
        verbose_name_plural = "Gallery Images"

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        # _committed is False only while a newly uploaded file awaits saving.
        if self.image and not self.image._committed:
            self._prepare_upload()
        super().save(*args, **kwargs)

    def _prepare_upload(self):
        """Cap the size, apply the camera's rotation and build the thumbnail."""
        self.image.open()
        original = Image.open(self.image)
        # iPhones produce MPO files, which are JPEGs with extra frames.
        image_format = 'JPEG' if original.format in (None, 'MPO') else original.format
        rotated = original.getexif().get(0x0112, 1) != 1
        picture = ImageOps.exif_transpose(original)
        oversized = picture.width > self.MAX_SIZE[0] or picture.height > self.MAX_SIZE[1]
        name = os.path.basename(self.image.name)

        if oversized or rotated:
            picture.thumbnail(self.MAX_SIZE, Image.Resampling.LANCZOS)
            buffer = BytesIO()
            picture.save(buffer, format=image_format, quality=88)
            self.image = ContentFile(buffer.getvalue(), name=name)

        self.width, self.height = picture.size

        thumb = picture.convert('RGBA')
        thumb.thumbnail(self.THUMB_SIZE, Image.Resampling.LANCZOS)
        canvas = Image.new('RGB', thumb.size, 'white')
        canvas.paste(thumb, mask=thumb.getchannel('A'))
        buffer = BytesIO()
        canvas.save(buffer, format='JPEG', quality=82, optimize=True, progressive=True)
        self.thumbnail = ContentFile(
            buffer.getvalue(), name=os.path.splitext(name)[0] + '.jpg')
        self.image.seek(0)

    @property
    def thumb_url(self):
        """Thumbnail, or the original for images uploaded before thumbnails existed."""
        return self.thumbnail.url if self.thumbnail else self.image.url

    @property
    def aspect_ratio(self):
        return self.width / self.height if self.width and self.height else 1.5

    @property
    def css_ratio(self):
        """Aspect ratio for the gallery rows, limited so no photo becomes a sliver."""
        return f'{min(max(self.aspect_ratio, 0.6), 2.6):.3f}'


class SocialMediaLink(models.Model):
    """
    A social media account for the association.

    Drives the social icons in the site header and footer, and labels the
    posts shown in the homepage social feed.
    """
    PLATFORM_CHOICES = [
        ('facebook', 'Facebook'),
        ('twitter', 'X (Twitter)'),
        ('instagram', 'Instagram'),
        ('linkedin', 'LinkedIn'),
        ('youtube', 'YouTube'),
        ('tiktok', 'TikTok'),
        ('whatsapp', 'WhatsApp'),
        ('telegram', 'Telegram'),
        ('threads', 'Threads'),
        ('other', 'Other'),
    ]

    # Bootstrap Icons class per platform, used when no custom icon is given.
    PLATFORM_ICONS = {
        'facebook': 'bi-facebook',
        'twitter': 'bi-twitter-x',
        'instagram': 'bi-instagram',
        'linkedin': 'bi-linkedin',
        'youtube': 'bi-youtube',
        'tiktok': 'bi-tiktok',
        'whatsapp': 'bi-whatsapp',
        'telegram': 'bi-telegram',
        'threads': 'bi-threads',
        'other': 'bi-link-45deg',
    }

    PLATFORM_COLORS = {
        'facebook': '#1877F2',
        'twitter': '#000000',
        'instagram': '#E4405F',
        'linkedin': '#0A66C2',
        'youtube': '#FF0000',
        'tiktok': '#000000',
        'whatsapp': '#25D366',
        'telegram': '#26A5E4',
        'threads': '#000000',
        'other': '#6c757d',
    }

    platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES)
    url = models.URLField(help_text="Full link to the account, e.g. https://facebook.com/akilimonigeria")
    handle = models.CharField(
        max_length=100, blank=True,
        help_text="Public handle without the @, e.g. akilimonigeria"
    )
    custom_icon = models.CharField(
        max_length=50, blank=True,
        help_text="Optional Bootstrap Icons class to override the default, e.g. 'bi-globe'"
    )
    show_in_header = models.BooleanField(default=True, help_text="Show this icon in the site header")
    show_in_footer = models.BooleanField(default=True, help_text="Show this icon in the site footer")
    order = models.PositiveIntegerField(default=0, help_text="Display order (0 = first)")
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order', 'platform']
        verbose_name = "Social Media Link"
        verbose_name_plural = "Social Media Links"

    def __str__(self):
        return f"{self.get_platform_display()} — {self.handle or self.url}"

    @property
    def icon_class(self):
        return self.custom_icon or self.PLATFORM_ICONS.get(self.platform, 'bi-link-45deg')

    @property
    def brand_color(self):
        return self.PLATFORM_COLORS.get(self.platform, '#6c757d')

    @property
    def display_handle(self):
        return f"@{self.handle}" if self.handle else self.get_platform_display()


class SocialPost(models.Model):
    """
    A single post shown in the homepage social feed.

    Two ways to fill one in:

    * paste the platform's own **embed code** (X/Instagram/Facebook "Embed post"),
      which renders the real post; or
    * upload an **image with a caption** and link it back to the original post,
      which always renders and needs no third-party script.

    If both are given the embed wins.
    """
    social_link = models.ForeignKey(
        SocialMediaLink,
        on_delete=models.CASCADE,
        related_name='posts',
        null=True, blank=True,
        help_text="Which account this post came from (drives the platform badge)"
    )
    caption = models.TextField(help_text="Post text, or a short summary of it")
    image = models.ImageField(
        upload_to='social/', blank=True, null=True,
        help_text="Screenshot or the post's own image. Used when no embed code is given."
    )
    embed_code = models.TextField(
        blank=True,
        help_text=(
            "Optional. Paste the platform's embed HTML (X → 'Embed post', "
            "Instagram → 'Embed'). Overrides the image when present."
        )
    )
    post_url = models.URLField(blank=True, help_text="Link to the original post")
    posted_at = models.DateTimeField(
        null=True, blank=True,
        help_text="When the post went out (used for ordering and the shown date)"
    )

    is_featured = models.BooleanField(default=False, help_text="Highlight this post in the feed")
    order = models.PositiveIntegerField(default=0, help_text="Display order (0 = first)")
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order', '-posted_at', '-created_at']
        verbose_name = "Social Post"
        verbose_name_plural = "Social Posts"

    def __str__(self):
        preview = self.caption[:60] + ('…' if len(self.caption) > 60 else '')
        return f"{self.platform_name}: {preview}"

    @property
    def platform_name(self):
        return self.social_link.get_platform_display() if self.social_link else 'Social'

    @property
    def icon_class(self):
        return self.social_link.icon_class if self.social_link else 'bi-share-fill'

    @property
    def brand_color(self):
        return self.social_link.brand_color if self.social_link else '#6c757d'

    @property
    def has_embed(self):
        return bool(self.embed_code.strip())
