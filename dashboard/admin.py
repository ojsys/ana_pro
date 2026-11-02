from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from django.utils.html import format_html
from django import forms
from decimal import Decimal
from datetime import date, datetime
from import_export.admin import ImportExportModelAdmin
from .models import (
    APIConfiguration, ParticipantRecord, AkilimoParticipant, DashboardMetrics,
    DataSyncLog, PartnerOrganization, UserProfile, Membership, Payment, MembershipPricing,
    PartnerService, PartnerGalleryImage,
    ANANigeriaPartner, MembershipType, Sector, MAX_ORGANIZATION_MEMBERS
)
from .resources import (
    APIConfigurationResource, PartnerOrganizationResource, UserProfileResource,
    AkilimoParticipantResource, ParticipantRecordResource, DataSyncLogResource,
    DashboardMetricsResource, MembershipResource, PaymentResource,
    MembershipPricingResource, UserResource
)
from .membership_service import sync_organization_membership


# Customize Admin Site
class AkilimoAdminSite(admin.AdminSite):
    site_header = 'AKILIMO Nigeria Administration'
    site_title = 'AKILIMO Admin'
    index_title = 'Welcome to AKILIMO Nigeria Administration'

    def get_app_list(self, request):
        """
        Return a sorted list of all the installed apps with custom ordering.
        """
        app_list = super().get_app_list(request)

        # Define custom ordering for models within the Dashboard app
        model_order = {
            'Sectors': -1,
            'Membership Types': 0,
            'Membership Pricing': 1,  # Put pricing first for easy access
            'Memberships': 2,
            'Payments': 3,
            'Partner Organizations': 4,
            'User Profiles': 5,
            'AKILIMO Participants': 6,
            'Participant Records': 7,
            'Dashboard Metrics': 8,
            'Data Sync Logs': 9,
            'API Configurations': 10,
        }

        # Sort models within each app
        for app in app_list:
            if app['app_label'] == 'dashboard':
                app['models'].sort(
                    key=lambda x: model_order.get(x['name'], 999)
                )

        return app_list


# Use custom admin site (comment out if you want to use default)
# admin_site = AkilimoAdminSite(name='akilimo_admin')

@admin.register(APIConfiguration)
class APIConfigurationAdmin(ImportExportModelAdmin):
    resource_class = APIConfigurationResource
    list_display = ['name', 'is_active', 'created_at', 'updated_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'is_active')
        }),
        ('API Configuration', {
            'fields': ('base_url', 'token')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

@admin.register(ParticipantRecord)
class ParticipantRecordAdmin(ImportExportModelAdmin):
    resource_class = ParticipantRecordResource
    list_display = ['external_id', 'gender', 'state', 'location', 'training_date', 'created_at']
    list_filter = ['gender', 'state', 'usecase', 'event_type', 'training_date', 'created_at']
    search_fields = ['external_id', 'location', 'facilitator', 'state', 'lga']
    readonly_fields = ['external_id', 'created_at', 'updated_at']
    date_hierarchy = 'training_date'
    
    fieldsets = (
        ('Participant Information', {
            'fields': ('external_id', 'usecase', 'gender', 'age_group')
        }),
        ('Location Details', {
            'fields': ('location', 'state', 'lga')
        }),
        ('Training Information', {
            'fields': ('event_type', 'training_date', 'facilitator')
        }),
        ('Cassava Production', {
            'fields': ('farm_size', 'previous_yield', 'expected_yield')
        }),
        ('Metadata', {
            'fields': ('raw_data', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related()

@admin.register(DashboardMetrics)
class DashboardMetricsAdmin(ImportExportModelAdmin):
    resource_class = DashboardMetricsResource
    list_display = ['metric_type', 'metric_name', 'period_start', 'period_end', 'is_current', 'computed_at']
    list_filter = ['metric_type', 'is_current', 'computed_at']
    search_fields = ['metric_name', 'metric_type']
    readonly_fields = ['computed_at']
    date_hierarchy = 'computed_at'
    
    fieldsets = (
        ('Metric Information', {
            'fields': ('metric_type', 'metric_name', 'metric_value')
        }),
        ('Time Period', {
            'fields': ('period_start', 'period_end')
        }),
        ('Status', {
            'fields': ('is_current', 'computed_at')
        }),
    )

@admin.register(DataSyncLog)
class DataSyncLogAdmin(ImportExportModelAdmin):
    resource_class = DataSyncLogResource
    list_display = ['sync_type', 'status', 'records_processed', 'records_created', 'records_updated', 'started_at', 'duration_seconds']
    list_filter = ['sync_type', 'status', 'started_at']
    search_fields = ['sync_type', 'error_message']
    readonly_fields = ['started_at', 'completed_at', 'duration_seconds']
    date_hierarchy = 'started_at'
    
    fieldsets = (
        ('Sync Information', {
            'fields': ('sync_type', 'status', 'initiated_by')
        }),
        ('Results', {
            'fields': ('records_processed', 'records_created', 'records_updated')
        }),
        ('Timing', {
            'fields': ('started_at', 'completed_at', 'duration_seconds')
        }),
        ('Error Details', {
            'fields': ('error_message', 'error_details'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('initiated_by')


class PartnerServiceInline(admin.TabularInline):
    model = PartnerService
    extra = 0
    fields = ['title', 'icon', 'order', 'is_active']


class PartnerGalleryImageInline(admin.TabularInline):
    model = PartnerGalleryImage
    extra = 0
    fields = ['image', 'caption', 'location', 'taken_on', 'order', 'is_active']


class OrganizationMemberInline(admin.TabularInline):
    model = UserProfile
    fk_name = 'partner_organization'
    fields = ['user', 'position', 'phone_number', 'is_partner_admin']
    readonly_fields = ['user', 'position', 'phone_number']
    extra = 0
    can_delete = False
    verbose_name = 'Member'
    verbose_name_plural = f'Members (up to {MAX_ORGANIZATION_MEMBERS})'

    def has_add_permission(self, request, obj=None):
        # Members are added by the organization's admin, or by linking a user's profile.
        return False


class SectorMembershipTypeInline(admin.TabularInline):
    model = MembershipType
    fields = ['name', 'requires_details', 'registration_fee', 'annual_dues', 'is_active', 'display_order']
    extra = 1
    verbose_name = 'Option'
    verbose_name_plural = 'Options (each with its own fees)'
    show_change_link = True


@admin.register(Sector)
class SectorAdmin(admin.ModelAdmin):
    list_display = ['name', 'option_list', 'is_active', 'display_order']
    list_editable = ['is_active', 'display_order']
    search_fields = ['name']
    readonly_fields = ['created_at', 'updated_at']
    fields = ['name', 'description', 'is_active', 'display_order', 'created_at', 'updated_at']
    inlines = [SectorMembershipTypeInline]

    @admin.display(description='Options')
    def option_list(self, obj):
        return ', '.join(t.name for t in obj.membership_types.all()) or '—'

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('membership_types')


@admin.register(MembershipType)
class MembershipTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'sector', 'code', 'registration_fee', 'annual_dues', 'organization_count', 'is_active', 'display_order']
    list_editable = ['registration_fee', 'annual_dues', 'is_active', 'display_order']
    list_filter = ['sector', 'is_active']
    search_fields = ['name', 'code', 'description', 'sector__name']
    prepopulated_fields = {'code': ('name',)}
    readonly_fields = ['created_at', 'updated_at']
    fieldsets = (
        (None, {
            'fields': ('sector', 'name', 'code', 'requires_details', 'description', 'is_active', 'display_order'),
        }),
        ('Fees (Naira)', {
            'fields': ('registration_fee', 'annual_dues'),
            'description': (
                'What every organization of this type pays. The whole organization, up to '
                f'{MAX_ORGANIZATION_MEMBERS} people, is covered by one payment. A change applies '
                'to the next payment.'
            ),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )

    def get_queryset(self, request):
        from django.db.models import Count
        return super().get_queryset(request).select_related('sector').annotate(org_count=Count('organizations'))

    @admin.display(description='Organizations', ordering='org_count')
    def organization_count(self, obj):
        return obj.org_count


@admin.register(PartnerOrganization)
class PartnerOrganizationAdmin(ImportExportModelAdmin):
    resource_class = PartnerOrganizationResource
    list_display = ['name', 'code', 'status_display', 'membership_category', 'member_count', 'organization_type', 'city', 'state', 'requested_by', 'is_featured', 'feature_order', 'is_active', 'total_farmers', 'created_at']
    list_filter = ['status', 'membership_category__sector', 'membership_category', 'organization_type', 'state', 'country', 'is_featured', 'is_active', 'created_at']
    search_fields = ['name', 'code', 'contact_person', 'email', 'city']
    readonly_fields = ['created_at', 'updated_at', 'joined_program_date', 'requested_by', 'approved_by', 'approved_at']
    list_editable = ['membership_category', 'is_featured', 'feature_order']
    list_select_related = ['membership_category__sector', 'requested_by']
    actions = ['approve_organizations', 'reject_organizations']
    prepopulated_fields = {'slug': ('name',)}
    inlines = [OrganizationMemberInline, PartnerServiceInline, PartnerGalleryImageInline]

    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'code', 'slug', 'description', 'organization_type', 'is_active')
        }),
        ('Membership', {
            'fields': ('membership_category', 'sector_details'),
            'description': (
                'The membership type sets the registration fee and annual dues this organization pays '
                '(add types and edit their fees in <strong>Membership Types</strong>). A change applies to '
                'the next payment. An organization membership covers up to '
                f'{MAX_ORGANIZATION_MEMBERS} people; its partner admin adds the others.'
            )
        }),
        ('Public Partner Page', {
            'fields': ('has_public_page', 'about', 'mission', 'areas_of_work', 'cover_image',
                       'facebook_url', 'twitter_url', 'linkedin_url'),
            'description': (
                'Content for this organization\'s own page on the public website. '
                'A user linked to this organization whose profile has '
                '<strong>Is partner admin</strong> ticked can edit these fields themselves '
                'at <code>/partners/&lt;slug&gt;/manage/</code>.'
            )
        }),
        ('Approval Status', {
            'fields': ('status', 'requested_by', 'approved_by', 'approved_at', 'rejection_reason'),
            'classes': ('collapse',)
        }),
        ('Contact Information', {
            'fields': ('contact_person', 'email', 'phone_number', 'website')
        }),
        ('Visual Branding', {
            'fields': ('logo', 'is_featured', 'feature_order', 'success_story')
        }),
        ('Location', {
            'fields': ('address', 'city', 'state', 'country')
        }),
        ('Dates', {
            'fields': ('established_date', 'joined_program_date')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def status_display(self, obj):
        """Display status as a colored badge"""
        return obj.status_badge
    status_display.short_description = 'Status'
    status_display.allow_tags = True

    def total_farmers(self, obj):
        return obj.total_farmers
    total_farmers.short_description = 'Total Farmers'

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        # Membership types are labelled with their sector.
        if db_field.name == 'membership_category':
            kwargs['queryset'] = MembershipType.objects.select_related('sector')
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    @admin.display(description='Members')
    def member_count(self, obj):
        return f'{obj.member_profiles().count()}/{MAX_ORGANIZATION_MEMBERS}'

    @admin.action(description='Approve selected organizations')
    def approve_organizations(self, request, queryset):
        """Approve selected pending organizations"""
        from django.utils import timezone
        from django.contrib import messages

        pending_orgs = queryset.filter(status=PartnerOrganization.STATUS_PENDING)
        count = pending_orgs.count()

        if count == 0:
            messages.warning(request, 'No pending organizations selected.')
            return

        # Update organizations
        pending_orgs.update(
            status=PartnerOrganization.STATUS_APPROVED,
            approved_by=request.user,
            approved_at=timezone.now(),
            is_active=True
        )

        # Send notifications to requesting users
        for org in pending_orgs:
            if org.requested_by and org.requested_by.email:
                # You can implement email notification here
                pass

        messages.success(request, f'Successfully approved {count} organization(s).')

    @admin.action(description='Reject selected organizations')
    def reject_organizations(self, request, queryset):
        """Reject selected pending organizations"""
        from django.utils import timezone
        from django.contrib import messages

        pending_orgs = queryset.filter(status=PartnerOrganization.STATUS_PENDING)
        count = pending_orgs.count()

        if count == 0:
            messages.warning(request, 'No pending organizations selected.')
            return

        # Update organizations
        pending_orgs.update(
            status=PartnerOrganization.STATUS_REJECTED,
            approved_by=request.user,
            approved_at=timezone.now(),
            is_active=False
        )

        # Send notifications to requesting users
        for org in pending_orgs:
            if org.requested_by and org.requested_by.email:
                # You can implement email notification here
                pass

        messages.warning(request, f'Rejected {count} organization(s). You can add rejection reasons in the individual organization details.')


@admin.register(AkilimoParticipant)
class AkilimoParticipantAdmin(ImportExportModelAdmin):
    resource_class = AkilimoParticipantResource
    list_display = ['external_id', 'full_name', 'farmer_gender', 'admin_level1', 'partner', 'event_date', 'crop']
    list_filter = ['farmer_gender', 'admin_level1', 'partner', 'crop', 'event_type', 'age_category', 'country']
    search_fields = ['external_id', 'farmer_first_name', 'farmer_surname', 'event_city', 'partner']
    readonly_fields = ['external_id', 'created_at', 'updated_at', 'api_created_on', 'source_submitted_on']
    date_hierarchy = 'event_date'
    
    fieldsets = (
        ('Identification', {
            'fields': ('external_id', 'source_id', 'usecase', 'usecase_ref_id')
        }),
        ('Farmer Information', {
            'fields': ('farmer_first_name', 'farmer_surname', 'farmer_gender', 'farmer_age', 'age_category', 'farmer_phone_no', 'farmer_own_phone')
        }),
        ('Organization Details', {
            'fields': ('farmer_organization', 'farmer_position', 'farmer_relationship', 'participants_type')
        }),
        ('Event Information', {
            'fields': ('event_date', 'event_year', 'event_month', 'event_type', 'event_format', 'event_city', 'event_venue', 'event_geopoint')
        }),
        ('Geographic Information', {
            'fields': ('country', 'admin_level1', 'admin_level2')
        }),
        ('Partner Information', {
            'fields': ('partner', 'org_first_name', 'org_surname', 'org_phone_no')
        }),
        ('Agricultural Information', {
            'fields': ('crop', 'thematic_area', 'thematic_area_overall')
        }),
        ('Data Source', {
            'fields': ('data_source', 'source_submitted_on', 'api_created_on')
        }),
        ('Metadata', {
            'fields': ('raw_data', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request)


# Inline admin for UserProfile
class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = True  # Allow deletion when user is deleted
    verbose_name_plural = 'Profile'
    max_num = 1  # Only one profile per user
    extra = 0  # Don't show extra empty forms
    
    fieldsets = (
        ('Partner Information', {
            'fields': ('partner_organization', 'partner_name', 'position', 'department')
        }),
        ('Contact Information', {
            'fields': ('phone_number',)
        }),
        ('Status', {
            'fields': ('is_partner_admin', 'is_partner_verified', 'profile_completed', 'profile_completion_date'),
            'description': (
                '<strong>Is partner admin</strong> lets this user edit their organization\'s '
                'public partner page — about, services and gallery. Being linked to a partner '
                'organization is not on its own enough.'
            )
        }),
        ('Preferences', {
            'fields': ('email_notifications', 'dashboard_preferences'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    readonly_fields = ('profile_completion_date', 'created_at', 'updated_at')


# Extend User Admin with Import/Export functionality
class UserAdmin(ImportExportModelAdmin, BaseUserAdmin):
    resource_class = UserResource
    inlines = (UserProfileInline,)

    # Ensure list_display includes all necessary fields
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_staff', 'date_joined', 'last_login')
    list_filter = BaseUserAdmin.list_filter + ('date_joined', 'last_login')
    # Newest sign-ups first.
    ordering = ('-date_joined',)

    def get_inline_instances(self, request, obj=None):
        if not obj:
            return list()
        return super().get_inline_instances(request, obj)


# Re-register UserAdmin
admin.site.unregister(User)
admin.site.register(User, UserAdmin)


@admin.register(UserProfile)
class UserProfileAdmin(ImportExportModelAdmin):
    resource_class = UserProfileResource
    list_display = ['user', 'partner_name', 'partner_organization', 'position', 'is_partner_admin', 'is_partner_verified', 'profile_completed', 'created_at']
    list_editable = ['is_partner_admin']
    list_filter = ['is_partner_admin', 'partner_organization', 'is_partner_verified', 'profile_completed', 'email_notifications', 'created_at']
    search_fields = ['user__username', 'user__first_name', 'user__last_name', 'phone_number', 'position']
    readonly_fields = ['profile_completion_date', 'created_at', 'updated_at']
    
    fieldsets = (
        ('User Information', {
            'fields': ('user',)
        }),
        ('Partner Information', {
            'fields': ('partner_organization', 'partner_name', 'position', 'department')
        }),
        ('Contact Information', {
            'fields': ('phone_number', 'profile_photo')
        }),
        ('Status', {
            'fields': ('is_partner_verified', 'profile_completed', 'profile_completion_date')
        }),
        ('Preferences', {
            'fields': ('email_notifications', 'dashboard_preferences'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user', 'partner_organization')


# Inline for showing payments in Membership admin
class PaymentInline(admin.TabularInline):
    """Show all payments for this membership"""
    model = Payment
    extra = 0
    can_delete = False
    readonly_fields = [
        'payment_id_short', 'payment_purpose_display', 'amount_with_currency',
        'status_badge', 'subscription_year', 'paid_at', 'created_at'
    ]
    fields = [
        'payment_id_short', 'payment_purpose_display', 'subscription_year',
        'amount_with_currency', 'status_badge', 'payment_method', 'paid_at'
    ]

    def has_add_permission(self, request, obj=None):
        return False

    @admin.action(description="Resend confirmation and receipt email")
    def resend_receipt_email(self, request, queryset):
        from .emails import send_payment_emails
        payments = queryset.filter(status='successful')
        skipped = queryset.count() - payments.count()
        payments.update(receipt_email_sent_at=None)
        sent = sum(1 for payment in payments if send_payment_emails(payment.pk))
        self.message_user(request, f"Sent {sent} receipt email(s).")
        if sent < payments.count():
            self.message_user(request, f"{payments.count() - sent} could not be sent; check the email settings and logs.",
                              level=messages.WARNING)
        if skipped:
            self.message_user(request, f"Skipped {skipped} payment(s) that aren't successful.", level=messages.WARNING)

    def payment_id_short(self, obj):
        """Display shortened payment ID with link"""
        if obj.pk:
            url = f'/admin/dashboard/payment/{obj.pk}/change/'
            return format_html('<a href="{}">{}</a>', url, str(obj.payment_id)[:8].upper())
        return '-'
    payment_id_short.short_description = 'Payment ID'

    def payment_purpose_display(self, obj):
        """Display payment purpose with badge"""
        colors = {'registration': 'primary', 'annual_dues': 'success'}
        color = colors.get(obj.payment_purpose, 'secondary')
        return format_html(
            '<span class="badge bg-{}">{}</span>',
            color,
            obj.get_payment_purpose_display() if obj.pk else '-'
        )
    payment_purpose_display.short_description = 'Purpose'

    def amount_with_currency(self, obj):
        """Display amount with currency symbol"""
        if obj.pk:
            return f'₦{obj.amount:,.2f}'
        return '-'
    amount_with_currency.short_description = 'Amount'

    def status_badge(self, obj):
        """Display status with color coding"""
        if not obj.pk:
            return '-'
        status_colors = {
            'successful': 'success',
            'pending': 'warning',
            'processing': 'info',
            'failed': 'danger',
        }
        color = status_colors.get(obj.status, 'secondary')
        return format_html('<span class="badge bg-{}">{}</span>', color, obj.get_status_display())
    status_badge.short_description = 'Status'


# Custom Form for Membership with better date/time widgets
class MembershipAdminForm(forms.ModelForm):
    """Custom form for Membership admin with date/time pickers"""

    class Meta:
        model = Membership
        fields = '__all__'
        widgets = {
            'subscription_start_date': forms.DateInput(attrs={'type': 'date'}),
            'subscription_end_date': forms.DateInput(attrs={'type': 'date'}),
            # Use Django admin's default widgets for DateTimeFields
            # They provide proper date/time selection functionality
        }


@admin.register(Membership)
class MembershipAdmin(ImportExportModelAdmin):
    resource_class = MembershipResource
    form = MembershipAdminForm  # Use custom form with date/time pickers
    inlines = [PaymentInline]  # Show payment history inline

    list_display = [
        'certificate_number', 'member', 'membership_type', 'subscription_status_display',
        'registration_status', 'free_membership_badge', 'subscription_year_display',
        'recent_payment_info', 'access_status', 'created_at'
    ]
    list_filter = [
        'membership_type', 'status', 'is_free_membership', 'registration_paid',
        'has_platform_access', 'access_suspended', 'subscription_year', 'created_at'
    ]
    search_fields = ['certificate_number', 'member__username', 'member__first_name', 'member__last_name', 'member__email']
    readonly_fields = [
        'membership_id', 'certificate_number', 'qr_code', 'created_at', 'updated_at',
        'subscription_status_text', 'has_active_subscription', 'days_until_expiry', 'needs_renewal'
    ]
    date_hierarchy = 'created_at'
    actions = [
        'activate_subscription', 'suspend_access', 'restore_access',
        'mark_annual_dues_paid_current_year', 'mark_annual_dues_paid_next_year',
        'grant_free_membership_action', 'revoke_free_membership_action'
    ]

    fieldsets = (
        ('Member Information', {
            'fields': ('member', 'membership_type', 'status')
        }),
        ('Registration Payment', {
            'fields': ('registration_paid', 'registration_payment_date'),
            'description': 'One-time registration fee tracking'
        }),
        ('Free Membership', {
            'fields': ('is_free_membership', 'free_membership_granted_at'),
            'description': (
                'Set automatically when Site Settings &rarr; Registration Mode is <strong>Free</strong>. '
                'Free members hold a full membership for the current year without paying.'
            )
        }),
        ('Annual Dues Subscription', {
            'fields': (
                'subscription_year', 'annual_dues_paid_for_year',
                'subscription_start_date', 'subscription_end_date',
                'last_annual_dues_payment_date'
            ),
            'description': (
                'Annual membership dues tracking. '
                '<strong>Automatic:</strong> When a Paystack payment is successful, these fields update automatically. '
                '<strong>Manual:</strong> Use date pickers for custom periods, or use admin actions to mark as paid. '
                'See payment history below.'
            )
        }),
        ('Access Control', {
            'fields': (
                'has_platform_access', 'can_download_certificate', 'can_download_id_card',
                'access_suspended', 'access_suspended_reason'
            ),
            'classes': ('collapse',)
        }),
        ('Subscription Status (Read-Only)', {
            'fields': ('subscription_status_text', 'has_active_subscription', 'days_until_expiry', 'needs_renewal'),
            'classes': ('collapse',)
        }),
        ('Legacy Fields', {
            'fields': ('start_date', 'end_date'),
            'classes': ('collapse',),
            'description': 'Kept for backward compatibility'
        }),
        ('Certificate & ID Card', {
            'fields': ('certificate_generated', 'id_card_generated', 'certificate_number')
        }),
        ('Verification', {
            'fields': ('qr_code',)
        }),
        ('Metadata', {
            'fields': ('membership_id', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def subscription_status_display(self, obj):
        """Display subscription status with color coding based on current status"""
        from datetime import date

        # Get real-time subscription status
        current_year = date.today().year

        if obj.access_suspended:
            status_text = "Suspended"
            color = "warning"
            icon = "⚠"
        elif obj.has_active_subscription:
            # Has active annual dues for current year
            status_text = "Active"
            color = "success"
            icon = "✓"
            if obj.annual_dues_paid_for_year:
                status_text = f"Active ({obj.annual_dues_paid_for_year})"
        elif obj.annual_dues_paid_for_year and obj.annual_dues_paid_for_year < current_year:
            # Paid for previous year but expired
            status_text = f"Expired ({obj.annual_dues_paid_for_year})"
            color = "danger"
            icon = "✗"
        elif obj.registration_paid and not obj.annual_dues_paid_for_year:
            # Registered but no annual dues paid yet
            status_text = "Registered (No Annual Dues)"
            color = "info"
            icon = "ℹ"
        else:
            # No active subscription
            status_text = "Inactive"
            color = "secondary"
            icon = "○"

        return format_html('<span class="badge bg-{}">{} {}</span>', color, icon, status_text)
    subscription_status_display.short_description = 'Subscription Status'

    def registration_status(self, obj):
        """Display registration payment status with date"""
        if obj.registration_paid:
            if obj.registration_payment_date:
                date_str = obj.registration_payment_date.strftime('%Y-%m-%d')
                return format_html(
                    '<span class="badge bg-success" title="Paid on {}">✓ Paid</span>',
                    date_str
                )
            return format_html('<span class="badge bg-success">✓ Paid</span>')
        return format_html('<span class="badge bg-warning">⚠ Pending</span>')
    registration_status.short_description = 'Registration'

    def recent_payment_info(self, obj):
        """Display most recent successful payment from Paystack"""
        recent_payment = obj.payments.filter(status='successful').order_by('-paid_at').first()

        if recent_payment:
            purpose_icons = {
                'registration': '🎫',
                'annual_dues': '💳'
            }
            icon = purpose_icons.get(recent_payment.payment_purpose, '💰')

            if recent_payment.paid_at:
                # Show relative time (e.g., "2 days ago")
                from django.utils.timesince import timesince
                time_ago = timesince(recent_payment.paid_at)

                return format_html(
                    '<span title="₦{} - {}">{} {} ago</span>',
                    f'{recent_payment.amount:,.2f}',
                    recent_payment.get_payment_purpose_display(),
                    icon,
                    time_ago.split(',')[0]  # Show only the first part (e.g., "2 days" not "2 days, 3 hours")
                )

        return format_html('<span style="color: #999;">No payments</span>')
    recent_payment_info.short_description = 'Last Payment'

    def subscription_year_display(self, obj):
        """Display subscription year with status indicator"""
        from datetime import date
        current_year = date.today().year

        if obj.annual_dues_paid_for_year:
            # Format as string to prevent comma formatting from USE_THOUSAND_SEPARATOR
            year_str = str(obj.annual_dues_paid_for_year).replace(',', '')

            if obj.annual_dues_paid_for_year == current_year and obj.has_active_subscription:
                # Current year and active
                return format_html('<strong class="text-success">{} ✓</strong>', year_str)
            elif obj.annual_dues_paid_for_year < current_year:
                # Previous year - expired
                return format_html('<span class="text-danger">{} (Expired)</span>', year_str)
            else:
                return format_html('<strong>{}</strong>', year_str)
        return format_html('<span class="text-muted">-</span>')
    subscription_year_display.short_description = 'Annual Dues Year'

    def access_status(self, obj):
        """Display platform access status with clear indicators"""
        if obj.access_suspended:
            return format_html('<span class="badge bg-danger">🚫 Suspended</span>')
        elif obj.has_platform_access and obj.has_active_subscription:
            # Has both registration and active annual dues
            return format_html('<span class="badge bg-success">✓ Full Access</span>')
        elif obj.registration_paid and not obj.has_active_subscription:
            # Has registration but no active annual dues
            return format_html('<span class="badge bg-warning">⚠ Limited (No Annual Dues)</span>')
        else:
            # No access
            return format_html('<span class="badge bg-secondary">○ No Access</span>')
    access_status.short_description = 'Platform Access'

    @admin.action(description='Activate subscription for selected memberships')
    def activate_subscription(self, request, queryset):
        """Manually activate subscription for current year"""
        from datetime import date
        from django.contrib import messages

        current_year = date.today().year
        count = 0

        for membership in queryset:
            membership.subscription_year = current_year
            membership.annual_dues_paid_for_year = current_year
            membership.subscription_start_date = date(current_year, 1, 1)
            membership.subscription_end_date = date(current_year, 12, 31)
            membership.access_suspended = False
            membership.save()
            sync_organization_membership(membership)
            count += 1

        messages.success(request, f'Activated subscription for {count} membership(s) for year {current_year}.')

    @admin.action(description='Suspend access for selected memberships')
    def suspend_access(self, request, queryset):
        """Suspend access for selected memberships"""
        from django.contrib import messages

        count = queryset.update(access_suspended=True, has_platform_access=False)
        messages.warning(request, f'Suspended access for {count} membership(s).')

    @admin.action(description='Restore access for selected memberships')
    def restore_access(self, request, queryset):
        """Restore access for selected memberships"""
        from django.contrib import messages

        count = 0
        for membership in queryset:
            membership.access_suspended = False
            membership.save()  # This will trigger update_access_permissions
            count += 1

        messages.success(request, f'Restored access for {count} membership(s).')

    def mark_annual_dues_paid_current_year(self, request, queryset):
        """Mark selected members as having paid annual dues for current year"""
        from django.contrib import messages
        from django.utils import timezone

        current_year = date.today().year
        count = 0

        for membership in queryset:
            membership.annual_dues_paid_for_year = current_year
            membership.subscription_start_date = date(current_year, 1, 1)
            membership.subscription_end_date = date(current_year, 12, 31)
            membership.last_annual_dues_payment_date = timezone.now()
            membership.status = 'active'
            membership.access_suspended = False
            membership.save()
            sync_organization_membership(membership)
            count += 1

        messages.success(
            request,
            f'Marked {count} member(s) as paid for {current_year}. '
            f'Subscription dates set to Jan 1 - Dec 31, {current_year}.'
        )
    mark_annual_dues_paid_current_year.short_description = f'✓ Mark annual dues PAID for {date.today().year}'

    def mark_annual_dues_paid_next_year(self, request, queryset):
        """Mark selected members as having paid annual dues for next year"""
        from django.contrib import messages
        from django.utils import timezone

        current_year = date.today().year
        next_year = current_year + 1
        count = 0

        for membership in queryset:
            membership.annual_dues_paid_for_year = next_year
            membership.subscription_start_date = date(next_year, 1, 1)
            membership.subscription_end_date = date(next_year, 12, 31)
            membership.last_annual_dues_payment_date = timezone.now()
            membership.status = 'active'
            membership.access_suspended = False
            membership.save()
            sync_organization_membership(membership)
            count += 1

        messages.success(
            request,
            f'Marked {count} member(s) as paid for {next_year}. '
            f'Subscription dates set to Jan 1 - Dec 31, {next_year}.'
        )
    mark_annual_dues_paid_next_year.short_description = f'✓ Mark annual dues PAID for {date.today().year + 1}'

    def free_membership_badge(self, obj):
        """Show whether this membership was granted free of charge"""
        if obj.is_free_membership:
            return format_html('<span class="badge bg-info">🎁 Free</span>')
        return format_html('<span class="badge bg-light text-dark">Paid</span>')
    free_membership_badge.short_description = 'Fee'

    @admin.action(description='🎁 Grant FREE membership for the current year')
    def grant_free_membership_action(self, request, queryset):
        """Give selected members an active membership at no charge"""
        from django.contrib import messages
        from .membership_service import grant_free_membership

        count = 0
        for membership in queryset.select_related('member'):
            sync_organization_membership(grant_free_membership(membership.member))
            count += 1

        messages.success(
            request,
            f'Granted a free membership to {count} member(s) for {date.today().year}.'
        )

    @admin.action(description='↩ Revoke free membership (member must pay)')
    def revoke_free_membership_action(self, request, queryset):
        """Remove free membership so the member has to pay"""
        from django.contrib import messages
        from .membership_service import revoke_free_membership

        count = 0
        for membership in queryset.filter(is_free_membership=True):
            sync_organization_membership(revoke_free_membership(membership))
            count += 1

        skipped = queryset.count() - count
        messages.warning(
            request,
            f'Revoked free membership for {count} member(s).'
            + (f' {skipped} paying member(s) were left unchanged.' if skipped else '')
        )

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        # Everyone in an organization shares its membership.
        sync_organization_membership(obj)

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('member')


@admin.register(Payment)
class PaymentAdmin(ImportExportModelAdmin):
    resource_class = PaymentResource
    list_display = [
        'payment_id_short', 'membership', 'payment_purpose_display', 'amount_display',
        'payment_method', 'status_display', 'subscription_year', 'paid_at', 'created_at'
    ]
    list_filter = ['payment_purpose', 'payment_method', 'status', 'currency', 'subscription_year', 'paid_at', 'created_at']
    search_fields = ['payment_id', 'paystack_reference', 'membership__member__username', 'membership__member__email']
    readonly_fields = ['payment_id', 'created_at', 'updated_at', 'paid_at', 'receipt_email_sent_at',
                       'reviewed_by', 'reviewed_at', 'review_note']
    date_hierarchy = 'created_at'
    actions = ['resend_receipt_email']

    fieldsets = (
        ('Payment Information', {
            'fields': ('membership', 'payment_purpose', 'subscription_year', 'amount', 'currency', 'payment_method', 'status'),
            'description': 'Note: Changing payment status to "Successful" will automatically update the associated membership.'
        }),
        ('Payment Gateway', {
            'fields': ('paystack_reference', 'paystack_access_code', 'gateway_response')
        }),
        ('Transaction Details', {
            'fields': ('description', 'paid_at', 'receipt_email_sent_at')
        }),
        ('Staff Review', {
            'fields': ('reviewed_by', 'reviewed_at', 'review_note')
        }),
        ('Metadata', {
            'fields': ('payment_id', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def payment_id_short(self, obj):
        """Display shortened payment ID"""
        return str(obj.payment_id)[:8].upper()
    payment_id_short.short_description = 'Payment ID'

    def payment_purpose_display(self, obj):
        """Display payment purpose with color coding"""
        colors = {
            'registration': 'primary',
            'annual_dues': 'success',
        }
        color = colors.get(obj.payment_purpose, 'secondary')
        return format_html(
            '<span class="badge bg-{}">{}</span>',
            color,
            obj.get_payment_purpose_display()
        )
    payment_purpose_display.short_description = 'Purpose'

    def amount_display(self, obj):
        """Display amount with currency"""
        from decimal import Decimal
        # Convert to Decimal to avoid SafeString formatting issues
        amount_value = Decimal(str(obj.amount))
        formatted_amount = f'{amount_value:,.2f}'
        return format_html('<strong>₦{}</strong>', formatted_amount)
    amount_display.short_description = 'Amount'

    def status_display(self, obj):
        """Display status with color coding"""
        status_colors = {
            'successful': 'success',
            'pending': 'warning',
            'processing': 'info',
            'failed': 'danger',
            'cancelled': 'secondary',
            'refunded': 'warning',
        }
        color = status_colors.get(obj.status, 'secondary')
        return format_html('<span class="badge bg-{}">{}</span>', color, obj.get_status_display())
    status_display.short_description = 'Status'

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('membership__member')


@admin.register(MembershipPricing)
class MembershipPricingAdmin(ImportExportModelAdmin):
    resource_class = MembershipPricingResource
    list_display = ['payment_type_display', 'membership_type_display', 'price', 'is_active', 'description', 'created_at']
    list_filter = ['payment_type', 'membership_type', 'is_active', 'created_at']
    search_fields = ['description']
    readonly_fields = ['created_at', 'updated_at']
    list_editable = ['price', 'is_active']
    ordering = ['payment_type', 'membership_type']

    fieldsets = (
        ('Pricing Configuration', {
            'fields': ('payment_type', 'membership_type', 'price', 'description', 'is_active'),
            'description': (
                'Per-person rates for legacy individual members renewing their membership. '
                'Organization fees are set on each <strong>Membership Type</strong>. Prices are in Nigerian Naira (₦).'
            )
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def get_list_display_links(self, request, list_display):
        """Make payment_type_display and membership_type_display clickable"""
        return ['payment_type_display', 'membership_type_display']

    def payment_type_display(self, obj):
        """Display payment type with color coding"""
        colors = {
            'registration': 'primary',
            'annual_dues': 'success',
        }
        color = colors.get(obj.payment_type, 'secondary')
        return format_html(
            '<span class="badge bg-{}">{}</span>',
            color,
            obj.get_payment_type_display()
        )
    payment_type_display.short_description = 'Payment Type'

    def membership_type_display(self, obj):
        """Display membership type"""
        return obj.get_membership_type_display()
    membership_type_display.short_description = 'Membership Type'

    def price_display(self, obj):
        """Display price with currency formatting"""
        return format_html('<strong>₦{}</strong>', f'{Decimal(obj.price):,.2f}')
    price_display.short_description = 'Price'

    actions = ['activate_pricing', 'deactivate_pricing']

    def activate_pricing(self, request, queryset):
        """Activate selected pricing items"""
        updated = queryset.update(is_active=True)
        self.message_user(request, f'{updated} pricing item(s) activated successfully.')
    activate_pricing.short_description = 'Activate selected pricing'

    def deactivate_pricing(self, request, queryset):
        """Deactivate selected pricing items"""
        updated = queryset.update(is_active=False)
        self.message_user(request, f'{updated} pricing item(s) deactivated successfully.')
    deactivate_pricing.short_description = 'Deactivate selected pricing'


@admin.register(ANANigeriaPartner)
class ANANigeriaPartnerAdmin(admin.ModelAdmin):
    list_display = [
        'organization', 'contact_person', 'email', 'phone_number',
        'primary_category_display', 'is_uploading_data', 'is_integrated_akilimo',
        'partner_organization', 'is_active',
    ]
    list_filter = [
        'is_uploading_data', 'is_integrated_akilimo', 'is_active',
        'is_ngo', 'is_farmer_association', 'is_aggregator_buyer',
        'is_fertilizer_company', 'is_research_institute', 'is_university',
    ]
    search_fields = ['organization', 'contact_person', 'email']
    readonly_fields = ['primary_category_display', 'created_at', 'updated_at']
    autocomplete_fields = ['partner_organization']

    fieldsets = (
        ('Basic Info', {
            'fields': ('country', 'organization', 'contact_person', 'email', 'phone_number', 'partner_organization', 'is_active', 'notes')
        }),
        ('Agro-input Supplier', {
            'classes': ('collapse',),
            'fields': ('is_fertilizer_company', 'is_agrochemical_supplier', 'is_seed_dealer'),
        }),
        ('Development Org / Production Training', {
            'classes': ('collapse',),
            'fields': ('is_ngo', 'is_private_extension', 'is_national_extension_govt', 'is_farmer_association'),
        }),
        ('Marketing & Processing Industry', {
            'classes': ('collapse',),
            'fields': ('is_aggregator_buyer', 'is_industrial_flour_mill', 'is_starch_factory', 'is_local_processing_enterprise'),
        }),
        ('Digital Advisory', {
            'classes': ('collapse',),
            'fields': ('is_social_enterprise', 'is_govt_advisory_service'),
        }),
        ('Credit Provider', {
            'classes': ('collapse',),
            'fields': ('is_microcredit_institution', 'is_bank', 'is_cooperative_lending'),
        }),
        ('Government / Research', {
            'classes': ('collapse',),
            'fields': ('is_research_institute', 'is_university'),
        }),
        ('Platform Status', {
            'fields': ('is_uploading_data', 'is_integrated_akilimo'),
        }),
        ('Timestamps', {
            'classes': ('collapse',),
            'fields': ('created_at', 'updated_at'),
        }),
    )

    def primary_category_display(self, obj):
        return obj.primary_category
    primary_category_display.short_description = 'Primary Category'


@admin.register(PartnerService)
class PartnerServiceAdmin(admin.ModelAdmin):
    list_display = ['title', 'partner', 'icon', 'order', 'is_active']
    list_editable = ['order', 'is_active']
    list_filter = ['is_active', 'partner']
    search_fields = ['title', 'description', 'partner__name']
    autocomplete_fields = ['partner']


@admin.register(PartnerGalleryImage)
class PartnerGalleryImageAdmin(admin.ModelAdmin):
    list_display = ['thumbnail', 'caption', 'partner', 'location', 'taken_on', 'order', 'is_active']
    list_editable = ['order', 'is_active']
    list_filter = ['is_active', 'partner', 'taken_on']
    search_fields = ['caption', 'description', 'partner__name']
    autocomplete_fields = ['partner']
    readonly_fields = ['uploaded_by', 'created_at']

    @admin.display(description='Photo')
    def thumbnail(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="height:44px;width:70px;object-fit:cover;border-radius:4px;">',
                obj.image.url
            )
        return '—'
