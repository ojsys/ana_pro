from django.shortcuts import render, get_object_or_404, redirect
from django.views.generic import ListView, DetailView, TemplateView, RedirectView
from django.urls import reverse_lazy
from django.db.models import Q, Count
from django.core.cache import cache
from django.core.paginator import Paginator
import json

from django.http import Http404, JsonResponse
from django.views.decorators.http import require_GET
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from .models import (
    Page, NewsArticle, HomePageSection, TeamMember,
    PartnerShowcase, Testimonial, FAQ, ContactInfo, SiteSettings, Statistic,
    HeroSlide, MissionVision, OperationalPillar, PlatformFeature,
    TrainingProgram, SupportTeam, CallToAction, PageContent, GalleryImage,
    SocialMediaLink, SocialPost
)
from .gallery import gallery_collage
from dashboard.models import PartnerOrganization, AkilimoParticipant, ANANigeriaPartner


HOME_PARTNERS_LIMIT = 12


def _nigeria_farmers_by_partner():
    """Farmers reached in Nigeria per partner name (lower-cased), cached for an hour."""
    def compute():
        rows = (
            AkilimoParticipant.objects.filter(country='nigeria')
            .exclude(partner__isnull=True).exclude(partner='')
            .values('partner').annotate(count=Count('id'))
        )
        counts = {}
        for row in rows:
            key = row['partner'].strip().lower()
            counts[key] = counts.get(key, 0) + row['count']
        return counts
    return cache.get_or_set('home_nigeria_farmers_by_partner', compute, 60 * 60)


def top_partners(limit=HOME_PARTNERS_LIMIT):
    """
    Partners for the homepage: those marked Featured (in their feature order),
    then approved partners ranked by farmers reached in Nigeria, up to ``limit``.
    """
    counts = _nigeria_farmers_by_partner()

    def farmers(partner):
        names = {partner.name.strip().lower(), (partner.code or '').strip().lower()} - {''}
        return sum(counts.get(name, 0) for name in names)

    partners = list(PartnerOrganization.objects.filter(
        is_active=True, is_featured=True,
    ).order_by('feature_order', 'name')[:limit])

    others = PartnerOrganization.objects.filter(
        is_active=True, is_featured=False, status=PartnerOrganization.STATUS_APPROVED,
    )
    ranked = sorted(others, key=lambda p: (-farmers(p), p.name.lower()))
    partners += ranked[:limit - len(partners)]

    for partner in partners:
        partner.farmers_reached = farmers(partner)
    return partners


class HomeView(TemplateView):
    """Homepage view with dynamic sections"""
    template_name = 'website/home.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Get hero slides
        context['hero_slides'] = HeroSlide.objects.filter(
            is_active=True
        ).order_by('order')

        # Get mission and vision
        context['mission_vision'] = MissionVision.objects.filter(
            is_active=True
        ).first()

        # Get operational pillars
        context['operational_pillars'] = OperationalPillar.objects.filter(
            is_active=True
        ).order_by('order')

        # Get active homepage sections
        context['homepage_sections'] = HomePageSection.objects.filter(
            is_active=True
        ).order_by('order')

        # Get homepage statistics - compute real statistics from database
        context['homepage_statistics'] = self._get_real_statistics()

        # Social feed — admin-curated posts (embed code or image + caption)
        context['social_posts'] = SocialPost.objects.filter(
            is_active=True
        ).select_related('social_link')[:6]

        # Get featured content
        context['featured_news'] = NewsArticle.objects.filter(
            is_published=True,
            is_featured=True
        )[:3]

        context['featured_testimonials'] = Testimonial.objects.filter(
            is_active=True,
            is_featured=True
        )[:3]

        context['featured_partners'] = top_partners()

        # Get site settings
        try:
            context['site_settings'] = SiteSettings.objects.first()
        except SiteSettings.DoesNotExist:
            context['site_settings'] = None

        # Get CTA for homepage
        context['cta'] = CallToAction.objects.filter(
            is_active=True,
            placement__in=['home', 'all']
        ).first()

        # Photo collage, shared with the conference pages
        context['gallery'] = gallery_collage()

        return context

    def _get_real_statistics(self):
        """
        Compute real statistics from AkilimoParticipant data.
        Falls back to static Statistic model if no data available.
        """
        try:
            # Filter for Nigeria by default
            queryset = AkilimoParticipant.objects.filter(country='nigeria')

            if not queryset.exists():
                # Fallback to static statistics if no data
                return Statistic.objects.filter(
                    is_active=True,
                    show_on_homepage=True
                ).order_by('order')

            # Calculate statistics
            total_participants = queryset.count()

            # States: Nigeria only (queryset is already filtered to Nigeria)
            unique_states = queryset.exclude(
                admin_level1__isnull=True
            ).exclude(admin_level1='').values('admin_level1').distinct().count()

            # Partners: count from the official ANA Nigeria Partners table
            unique_partners = ANANigeriaPartner.objects.filter(is_active=True).count()

            unique_events = queryset.exclude(
                event_type__isnull=True
            ).exclude(event_type='').values('event_date', 'event_type', 'event_venue').distinct().count()

            unique_cities = queryset.exclude(
                event_city__isnull=True
            ).exclude(event_city='').values('event_city').distinct().count()

            extension_agents = queryset.exclude(
                org_first_name__isnull=True
            ).exclude(org_first_name='').values('org_first_name', 'org_surname').distinct().count()

            male_count = queryset.filter(farmer_gender__icontains='male').exclude(farmer_gender__icontains='female').count()
            female_count = queryset.filter(farmer_gender__icontains='female').count()

            # Format numbers
            def format_number(num):
                if num >= 1000000:
                    return f"{int(num/1000000)}M+"
                elif num >= 1000:
                    return f"{int(num/1000)}k+"
                elif num > 0:
                    return f"{num:,}+"
                else:
                    return "0"

            # Return statistics as list of dictionaries
            return [
                {
                    'icon': 'bi bi-people-fill',
                    'value': format_number(total_participants),
                    'label': 'Active Farmers',
                    'description': f'{male_count:,} male, {female_count:,} female'
                },
                {
                    'icon': 'bi bi-building',
                    'value': format_number(unique_partners),
                    'label': 'Partner Organizations',
                    'description': 'Working together for impact'
                },
                {
                    'icon': 'bi bi-geo-alt-fill',
                    'value': format_number(unique_cities),
                    'label': 'Locations',
                    'description': f'across {unique_states} cities'
                },
                {
                    'icon': 'bi bi-calendar-event',
                    'value': format_number(unique_events),
                    'label': 'Training Events',
                    'description': f'{extension_agents} extension agents'
                }
            ]
        except Exception:
            # Fallback to static statistics on error
            return Statistic.objects.filter(
                is_active=True,
                show_on_homepage=True
            ).order_by('order')


class GalleryView(TemplateView):
    """Every active gallery photo, with a filter button per category in use"""
    template_name = 'website/gallery.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        images = list(GalleryImage.objects.filter(is_active=True))
        used = {image.category for image in images}
        context['images'] = images
        context['categories'] = [c for c in GalleryImage.CATEGORY_CHOICES if c[0] in used]
        return context


class AboutView(TemplateView):
    """About page view"""
    template_name = 'website/about.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Get mission and vision
        context['mission_vision'] = MissionVision.objects.filter(
            is_active=True
        ).first()

        # Get operational pillars
        context['operational_pillars'] = OperationalPillar.objects.filter(
            is_active=True
        ).order_by('order')

        # Get support teams
        context['support_teams'] = SupportTeam.objects.filter(
            is_active=True
        ).order_by('order')

        # Get page content sections
        context['about_hero'] = PageContent.objects.filter(
            page_section='about_hero',
            is_active=True
        ).first()

        context['about_highlights'] = PageContent.objects.filter(
            page_section='about_highlights',
            is_active=True
        ).first()

        context['about_org_structure'] = PageContent.objects.filter(
            page_section='about_org_structure',
            is_active=True
        ).first()

        # Try to get About page content from CMS
        try:
            context['about_page'] = Page.objects.get(
                slug='about',
                is_published=True
            )
        except Page.DoesNotExist:
            context['about_page'] = None

        # Get team members by category
        context['bot_members'] = TeamMember.objects.filter(
            is_active=True,
            category='bot'
        ).order_by('order', 'name')

        context['exco_members'] = TeamMember.objects.filter(
            is_active=True,
            category='exco'
        ).order_by('order', 'name')

        context['staff_members'] = TeamMember.objects.filter(
            is_active=True,
            category='staff'
        ).order_by('order', 'name')

        # Get all team members for backward compatibility
        context['team_members'] = TeamMember.objects.filter(
            is_active=True
        ).order_by('category', 'order', 'name')

        # Get CTA for about page
        context['cta'] = CallToAction.objects.filter(
            is_active=True,
            placement__in=['about', 'all']
        ).first()

        return context


class ProgramsView(TemplateView):
    """Programs and services page"""
    template_name = 'website/programs.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Get platform features
        context['platform_features'] = PlatformFeature.objects.filter(
            is_active=True
        ).order_by('order')

        # Get training programs
        context['training_programs'] = TrainingProgram.objects.filter(
            is_active=True
        ).order_by('order')

        # Get page content sections
        context['programs_hero'] = PageContent.objects.filter(
            page_section='programs_hero',
            is_active=True
        ).first()

        context['programs_platform'] = PageContent.objects.filter(
            page_section='programs_platform',
            is_active=True
        ).first()

        # Try to get Programs page content from CMS
        try:
            context['programs_page'] = Page.objects.get(
                slug='programs',
                is_published=True
            )
        except Page.DoesNotExist:
            context['programs_page'] = None

        # Get CTA for programs page
        context['cta'] = CallToAction.objects.filter(
            is_active=True,
            placement__in=['programs', 'all']
        ).first()

        return context


class PartnersView(TemplateView):
    """Partners page view"""
    template_name = 'website/partners.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Primary: Nigeria-specific ANA partners from the official list
        ana_qs = ANANigeriaPartner.objects.filter(is_active=True).order_by('organization')
        context['ana_nigeria_partners'] = ana_qs

        # Counts for summary display
        context['ana_partners_total'] = ana_qs.count()
        context['ana_partners_integrated'] = ana_qs.filter(is_integrated_akilimo=True).count()
        context['ana_partners_uploading'] = ana_qs.filter(is_uploading_data=True).count()

        # Legacy: all PartnerOrganization records (kept for backward compatibility)
        context['all_partners'] = PartnerOrganization.objects.filter(
            is_active=True
        ).order_by('name')

        # Directory of organizations with a published partner page. Only ~1 in 5
        # ANA rows is linked to a PartnerOrganization, so without this the
        # majority of partner pages would have no route in from the website.
        context['public_partners'] = PartnerOrganization.objects.filter(
            is_active=True, has_public_page=True
        ).order_by('name')

        # Get featured partners
        context['featured_partners'] = PartnerOrganization.objects.filter(
            is_active=True,
            is_featured=True
        ).order_by('feature_order', 'name')

        # Get partner showcases (legacy)
        context['partner_showcases'] = PartnerShowcase.objects.filter(
            is_active=True
        ).order_by('display_order', 'partner__name')
        
        # Try to get Partners page content from CMS
        try:
            context['partners_page'] = Page.objects.get(
                slug='partners',
                is_published=True
            )
        except Page.DoesNotExist:
            context['partners_page'] = None

        # Get CTA for partners page
        context['cta'] = CallToAction.objects.filter(
            is_active=True,
            placement__in=['partners', 'all']
        ).first()

        return context


class TeamView(TemplateView):
    """Team page view"""
    template_name = 'website/team.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Get all active team members
        context['team_members'] = TeamMember.objects.filter(
            is_active=True
        ).order_by('order', 'name')
        
        # Try to get Team page content from CMS
        try:
            context['team_page'] = Page.objects.get(
                slug='team',
                is_published=True
            )
        except Page.DoesNotExist:
            context['team_page'] = None
            
        return context


class ContactView(TemplateView):
    """Contact page view"""
    template_name = 'website/contact.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Get contact information
        context['contact_offices'] = ContactInfo.objects.filter(
            is_active=True
        ).order_by('order', 'office_name')
        
        # Get primary contact
        try:
            context['primary_contact'] = ContactInfo.objects.get(
                is_primary=True,
                is_active=True
            )
        except ContactInfo.DoesNotExist:
            context['primary_contact'] = context['contact_offices'].first()
        
        # Try to get Contact page content from CMS
        try:
            context['contact_page'] = Page.objects.get(
                slug='contact',
                is_published=True
            )
        except Page.DoesNotExist:
            context['contact_page'] = None
            
        return context


class FAQView(TemplateView):
    """FAQ page view"""
    template_name = 'website/faq.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Get FAQs organized by category
        faqs = FAQ.objects.filter(is_active=True).order_by('category', 'order')
        
        # Group FAQs by category
        faq_categories = {}
        for faq in faqs:
            category = faq.get_category_display()
            if category not in faq_categories:
                faq_categories[category] = []
            faq_categories[category].append(faq)
        
        context['faq_categories'] = faq_categories
        
        return context


class NewsListView(ListView):
    """News articles listing view"""
    model = NewsArticle
    template_name = 'website/news_list.html'
    context_object_name = 'articles'
    paginate_by = 10
    
    def get_queryset(self):
        queryset = NewsArticle.objects.filter(is_published=True)
        
        # Filter by category if provided
        category = self.request.GET.get('category')
        if category:
            queryset = queryset.filter(category=category)
        
        # Search functionality
        search_query = self.request.GET.get('search')
        if search_query:
            queryset = queryset.filter(
                Q(title__icontains=search_query) |
                Q(excerpt__icontains=search_query) |
                Q(content__icontains=search_query)
            )
        
        return queryset.order_by('-published_date')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Add category choices for filtering
        context['categories'] = NewsArticle.CATEGORY_CHOICES
        context['current_category'] = self.request.GET.get('category', '')
        context['search_query'] = self.request.GET.get('search', '')
        
        # Get featured articles for sidebar
        context['featured_articles'] = NewsArticle.objects.filter(
            is_published=True,
            is_featured=True
        ).exclude(
            id__in=[article.id for article in context['articles']]
        )[:3]
        
        return context


class NewsDetailView(DetailView):
    """Individual news article view"""
    model = NewsArticle
    template_name = 'website/news_detail.html'
    context_object_name = 'article'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'
    
    def get_queryset(self):
        return NewsArticle.objects.filter(is_published=True)
    
    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        
        # Increment views count
        obj.views_count += 1
        obj.save(update_fields=['views_count'])
        
        return obj
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Get related articles
        context['related_articles'] = NewsArticle.objects.filter(
            is_published=True,
            category=self.object.category
        ).exclude(id=self.object.id)[:3]

        # Get CTA for news detail page
        context['cta'] = CallToAction.objects.filter(
            is_active=True,
            placement__in=['news', 'all']
        ).first()

        return context


class NewsCategoryView(NewsListView):
    """News articles filtered by category"""
    
    def get_queryset(self):
        category = self.kwargs.get('category')
        return NewsArticle.objects.filter(
            is_published=True,
            category=category
        ).order_by('-published_date')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        category = self.kwargs.get('category')
        # Get category display name
        category_dict = dict(NewsArticle.CATEGORY_CHOICES)
        context['category_name'] = category_dict.get(category, category)
        context['current_category'] = category
        
        return context


class PageDetailView(DetailView):
    """Dynamic page view for CMS pages"""
    model = Page
    template_name = 'website/page_detail.html'
    context_object_name = 'page'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'

    def get_queryset(self):
        return Page.objects.filter(is_published=True)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Get CTA for page detail
        context['cta'] = CallToAction.objects.filter(
            is_active=True,
            placement__in=['page', 'all']
        ).first()

        return context


class LoginRedirectView(RedirectView):
    """Redirect to dashboard login"""
    permanent = False
    
    def get_redirect_url(self, *args, **kwargs):
        # Redirect to dashboard login URL
        from django.urls import reverse
        return reverse('dashboard:login')


class RegisterRedirectView(RedirectView):
    """Redirect to dashboard registration"""
    permanent = False
    
    def get_redirect_url(self, *args, **kwargs):
        # Redirect to dashboard registration URL
        from django.urls import reverse
        return reverse('dashboard:register')


class DashboardRedirectView(RedirectView):
    """Redirect to dashboard"""
    permanent = False
    
    def get_redirect_url(self, *args, **kwargs):
        # Redirect to dashboard home
        from django.urls import reverse
        return reverse('dashboard:home')


# Context processor for global template variables
def website_context(request):
    """Global context processor for website templates"""
    context = {}
    
    try:
        site_settings = SiteSettings.objects.first()
        context['site_settings'] = site_settings
    except SiteSettings.DoesNotExist:
        context['site_settings'] = None
    
    # Get menu pages
    context['menu_pages'] = Page.objects.filter(
        is_published=True,
        show_in_menu=True
    ).order_by('menu_order', 'title')
    
    # Get primary contact info
    try:
        context['primary_contact'] = ContactInfo.objects.get(
            is_primary=True,
            is_active=True
        )
    except ContactInfo.DoesNotExist:
        context['primary_contact'] = ContactInfo.objects.filter(
            is_active=True
        ).first()

    # Social accounts for the header and footer icon rows
    social_links = list(SocialMediaLink.objects.filter(is_active=True))
    context['social_links'] = social_links
    context['header_social_links'] = [s for s in social_links if s.show_in_header]
    context['footer_social_links'] = [s for s in social_links if s.show_in_footer]

    return context


@require_GET
@cache_page(60 * 5)  # Cache for 5 minutes
def get_live_statistics(request):
    """
    API endpoint to fetch live statistics for the homepage.
    Returns real-time data from the AkilimoParticipant model.
    """
    try:
        # Filter for Nigeria by default (for Akilimo Nigeria Association)
        country_filter = request.GET.get('country', 'nigeria').lower()

        if country_filter == 'all':
            queryset = AkilimoParticipant.objects.all()
        else:
            queryset = AkilimoParticipant.objects.filter(country__iexact=country_filter)

        # Calculate statistics
        total_participants = queryset.count()

        # States: always Nigeria-only regardless of country_filter
        nigeria_qs = AkilimoParticipant.objects.filter(country='nigeria')
        unique_states = nigeria_qs.exclude(
            admin_level1__isnull=True
        ).exclude(admin_level1='').values('admin_level1').distinct().count()

        # Partners: count from the official ANA Nigeria Partners table
        unique_partners = ANANigeriaPartner.objects.filter(is_active=True).count()

        # Count participants with phone numbers
        connected_farmers = queryset.exclude(
            farmer_phone_no__isnull=True
        ).exclude(farmer_phone_no='').count()

        # Count unique training events
        unique_events = queryset.exclude(
            event_type__isnull=True
        ).exclude(event_type='').values('event_date', 'event_type', 'event_venue').distinct().count()

        # Count unique cities
        unique_cities = queryset.exclude(
            event_city__isnull=True
        ).exclude(event_city='').values('event_city').distinct().count()

        # Count extension agents (unique org persons)
        extension_agents = queryset.exclude(
            org_first_name__isnull=True
        ).exclude(org_first_name='').values('org_first_name', 'org_surname').distinct().count()

        # Gender breakdown
        male_count = queryset.filter(farmer_gender__icontains='male').exclude(farmer_gender__icontains='female').count()
        female_count = queryset.filter(farmer_gender__icontains='female').count()

        # Format numbers for display (e.g., 1500 -> "1k+", 1500000 -> "1M+")
        def format_number(num):
            if num >= 1000000:
                return f"{int(num/1000000)}M+"
            elif num >= 1000:
                return f"{int(num/1000)}k+"
            elif num > 0:
                return f"{num:,}+"
            else:
                return "0"

        # Return statistics in the format expected by the homepage
        statistics = [
            {
                'icon': 'bi bi-people-fill',
                'value': format_number(total_participants),
                'label': 'Active Farmers',
                'description': f'{male_count:,} male, {female_count:,} female',
                'raw_value': total_participants
            },
            {
                'icon': 'bi bi-building',
                'value': format_number(unique_partners),
                'label': 'Partner Organizations',
                'description': 'Nigeria ANA partners',
                'raw_value': unique_partners
            },
            {
                'icon': 'bi bi-geo-alt-fill',
                'value': format_number(unique_cities),
                'label': 'Locations',
                'description': f'across {unique_states} cities',
                'raw_value': unique_cities
            },
            {
                'icon': 'bi bi-calendar-event',
                'value': format_number(unique_events),
                'label': 'Training Events',
                'description': f'{extension_agents} extension agents',
                'raw_value': unique_events
            }
        ]

        return JsonResponse({
            'success': True,
            'statistics': statistics,
            'last_updated': queryset.order_by('-created_at').first().created_at.isoformat() if queryset.exists() else None
        })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
            'statistics': []
        }, status=500)


# ─── Public analytics ─────────────────────────────────────────────────────────

class AnalyticsView(TemplateView):
    """
    Public analytics page — open to every visitor, no login required.

    Reads the pre-computed snapshot (see dashboard.analytics), so the page
    renders instantly even though the underlying aggregation scans hundreds of
    thousands of participant records.
    """
    template_name = 'website/analytics.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from dashboard.analytics import get_analytics

        country = 'all' if self.request.GET.get('country') == 'all' else 'nigeria'
        data = get_analytics(country=country)

        context['analytics'] = data
        context['country'] = country
        context['totals'] = data['totals']
        context['computed_at'] = data.get('computed_at')

        # Charts are drawn client-side from this single blob. Pass the dict —
        # json_script serialises it; pre-dumping would double-encode it into a
        # JSON string and JSON.parse would hand the page a string, not an object.
        context['chart_data'] = {
            'by_gender': data['by_gender'],
            'by_state': data['by_state'],
            'by_lga': data['by_lga'],
            'by_age': data['by_age'],
            'by_year': data['by_year'],
            'by_partner': data['by_partner'],
            'by_event_type': data['by_event_type'],
        }
        return context


@require_GET
def analytics_api(request):
    """JSON feed of the same public analytics payload."""
    from dashboard.analytics import get_analytics

    country = 'all' if request.GET.get('country') == 'all' else 'nigeria'
    return JsonResponse(get_analytics(country=country))


# ─── Partner pages ────────────────────────────────────────────────────────────

def _partner_admin_or_403(request, partner):
    """
    Confirm the signed-in user may edit ``partner``.

    Access is granted to site staff, and to a user whose profile is linked to
    this organization *and* carries the is_partner_admin flag — being a member
    of a partner organization is not on its own permission to edit its public
    page.
    """
    from django.core.exceptions import PermissionDenied

    if request.user.is_staff or request.user.is_superuser:
        return True

    profile = getattr(request.user, 'profile', None)
    if (profile and profile.is_partner_admin
            and profile.partner_organization_id == partner.pk):
        return True

    raise PermissionDenied(
        "You do not have permission to manage this partner organization's page."
    )


class PartnerDetailView(DetailView):
    """Public detail page for one partner organization."""
    model = PartnerOrganization
    template_name = 'website/partner_detail.html'
    context_object_name = 'partner'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'

    def get_queryset(self):
        qs = PartnerOrganization.objects.filter(is_active=True)
        # Staff can preview a page that is not published yet.
        if not (self.request.user.is_authenticated and self.request.user.is_staff):
            qs = qs.filter(has_public_page=True)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        partner = self.object

        context['services'] = partner.services.filter(is_active=True)
        context['gallery_images'] = partner.gallery_images.filter(is_active=True)
        context['ana_partner'] = getattr(partner, 'ana_nigeria_partner', None)

        from dashboard.analytics import get_partner_analytics
        analytics = get_partner_analytics(partner.name)
        context['partner_analytics'] = analytics
        context['chart_data'] = {
            'by_gender': analytics['by_gender'],
            'by_state': analytics['by_state'],
            'by_year': analytics['by_year'],
        }

        # Can the current viewer edit this page?
        profile = getattr(self.request.user, 'profile', None) if self.request.user.is_authenticated else None
        context['can_manage'] = bool(
            self.request.user.is_authenticated and (
                self.request.user.is_staff
                or (profile and profile.is_partner_admin
                    and profile.partner_organization_id == partner.pk)
            )
        )
        return context


@login_required
def partner_manage(request, slug):
    """
    Partner self-service page: edit the About tab, and jump to services,
    gallery and analytics.
    """
    partner = get_object_or_404(PartnerOrganization, slug=slug, is_active=True)
    _partner_admin_or_403(request, partner)

    from .forms import PartnerProfileForm

    if request.method == 'POST':
        form = PartnerProfileForm(request.POST, request.FILES, instance=partner)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your partner page has been updated.')
            return redirect('website:partner_manage', slug=partner.slug)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = PartnerProfileForm(instance=partner)

    return render(request, 'website/partner_manage.html', {
        'partner': partner,
        'form': form,
        'active_tab': 'about',
        'services': partner.services.all(),
        'gallery_images': partner.gallery_images.all(),
    })


@login_required
def partner_manage_services(request, slug):
    """Add, edit and remove the services listed on a partner's page."""
    partner = get_object_or_404(PartnerOrganization, slug=slug, is_active=True)
    _partner_admin_or_403(request, partner)

    from .forms import PartnerServiceForm
    from dashboard.models import PartnerService

    edit_id = request.GET.get('edit')
    instance = None
    if edit_id:
        instance = get_object_or_404(PartnerService, pk=edit_id, partner=partner)

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'delete':
            service = get_object_or_404(PartnerService, pk=request.POST.get('service_id'), partner=partner)
            title = service.title
            service.delete()
            messages.success(request, f'Removed "{title}".')
            return redirect('website:partner_manage_services', slug=partner.slug)

        form = PartnerServiceForm(request.POST, instance=instance)
        if form.is_valid():
            service = form.save(commit=False)
            service.partner = partner
            service.save()
            messages.success(
                request,
                f'Updated "{service.title}".' if instance else f'Added "{service.title}".'
            )
            return redirect('website:partner_manage_services', slug=partner.slug)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = PartnerServiceForm(instance=instance)

    return render(request, 'website/partner_manage_services.html', {
        'partner': partner,
        'form': form,
        'editing': instance,
        'services': partner.services.all(),
        'active_tab': 'services',
    })


@login_required
def partner_manage_gallery(request, slug):
    """Upload and manage the photos of work done on a partner's page."""
    partner = get_object_or_404(PartnerOrganization, slug=slug, is_active=True)
    _partner_admin_or_403(request, partner)

    from .forms import PartnerGalleryImageForm
    from dashboard.models import PartnerGalleryImage

    edit_id = request.GET.get('edit')
    instance = None
    if edit_id:
        instance = get_object_or_404(PartnerGalleryImage, pk=edit_id, partner=partner)

    if request.method == 'POST':
        if request.POST.get('action') == 'delete':
            image = get_object_or_404(PartnerGalleryImage, pk=request.POST.get('image_id'), partner=partner)
            image.delete()
            messages.success(request, 'Photo removed from your gallery.')
            return redirect('website:partner_manage_gallery', slug=partner.slug)

        form = PartnerGalleryImageForm(request.POST, request.FILES, instance=instance)
        if form.is_valid():
            image = form.save(commit=False)
            image.partner = partner
            if not image.uploaded_by_id:
                image.uploaded_by = request.user
            image.save()
            messages.success(request, 'Photo saved.' if instance else 'Photo added to your gallery.')
            return redirect('website:partner_manage_gallery', slug=partner.slug)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = PartnerGalleryImageForm(instance=instance)

    return render(request, 'website/partner_manage_gallery.html', {
        'partner': partner,
        'form': form,
        'editing': instance,
        'gallery_images': partner.gallery_images.all(),
        'active_tab': 'gallery',
    })


@login_required
def partner_manage_analytics(request, slug):
    """The partner's own reach figures, drawn from AKILIMO participant records."""
    partner = get_object_or_404(PartnerOrganization, slug=slug, is_active=True)
    _partner_admin_or_403(request, partner)

    from dashboard.analytics import get_partner_analytics
    analytics = get_partner_analytics(partner.name, force_refresh=request.GET.get('refresh') == '1')

    return render(request, 'website/partner_manage_analytics.html', {
        'partner': partner,
        'analytics': analytics,
        'totals': analytics['totals'],
        'chart_data': {
            'by_gender': analytics['by_gender'],
            'by_state': analytics['by_state'],
            'by_year': analytics['by_year'],
            'by_event_type': analytics['by_event_type'],
        },
        'active_tab': 'analytics',
    })
