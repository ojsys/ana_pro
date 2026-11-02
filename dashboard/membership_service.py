"""
Registration mode helpers.

The site can run registration in one of two modes (Site Settings -> Registration Mode):

* ``free`` - anyone who signs up is immediately given an active membership for the
  current year. Nothing is charged and no Payment record is created.
* ``paid`` - the existing registration fee / annual dues flow is enforced.

Free memberships are flagged with ``Membership.is_free_membership`` so they can be
told apart from paying members, reported on, and revoked when the site switches back
to paid mode.
"""
import logging
from dataclasses import dataclass
from datetime import date

from django.db import transaction
from django.db.models import Exists, F, OuterRef
from django.utils import timezone

logger = logging.getLogger(__name__)

FREE = 'free'
PAID = 'paid'


def get_registration_mode():
    """
    Return the current registration mode ('free' or 'paid').

    Defaults to 'paid' when settings are unavailable (fresh install, mid-migration)
    so that a missing configuration row never gives membership away for free.
    """
    try:
        from website.models import SiteSettings
        site_settings = SiteSettings.objects.first()
        if site_settings:
            return site_settings.registration_mode
    except Exception:
        pass
    return PAID


def is_free_registration_mode():
    """True when membership is currently free."""
    return get_registration_mode() == FREE


def grant_free_membership(user, membership_type=None, save=True):
    """
    Give ``user`` an active membership for the current year at no charge.

    Safe to call repeatedly: an already-active free membership for the current year
    is left untouched, and a membership that has rolled into a new year is renewed.
    Paying members are never downgraded to a free membership.

    Returns the Membership instance, or None if one could not be created.
    """
    from .models import Membership

    current_year = date.today().year

    defaults = {'status': 'active'}
    if membership_type:
        defaults['membership_type'] = membership_type

    membership, created = Membership.objects.get_or_create(member=user, defaults=defaults)

    type_changed = bool(membership_type) and membership.membership_type != membership_type
    if type_changed:
        membership.membership_type = membership_type

    # A paying member with a live subscription keeps what they paid for.
    if not membership.is_free_membership and membership.has_active_subscription:
        if type_changed:
            membership.save()
        return membership

    already_current = (
        membership.is_free_membership
        and membership.annual_dues_paid_for_year == current_year
        and membership.subscription_end_date == date(current_year, 12, 31)
        and not membership.access_suspended
    )
    if already_current and not created:
        if type_changed:
            membership.save()
        return membership

    membership.is_free_membership = True
    membership.free_membership_granted_at = timezone.now()
    membership.status = 'active'
    membership.access_suspended = False
    membership.access_suspended_reason = ''

    # Registration fee is waived in free mode.
    membership.registration_paid = True
    if not membership.registration_payment_date:
        membership.registration_payment_date = timezone.now()

    # Grant the current subscription year so certificates, ID cards and platform
    # access all unlock through the normal access rules.
    membership.subscription_year = current_year
    membership.annual_dues_paid_for_year = current_year
    membership.subscription_start_date = date(current_year, 1, 1)
    membership.subscription_end_date = date(current_year, 12, 31)

    if save:
        membership.save()

    logger.info(
        "Free membership granted to %s for %s (created=%s)",
        user.get_username(), current_year, created
    )
    return membership


def revoke_free_membership(membership, keep_registration=False):
    """
    Turn a free membership back into an unpaid one.

    ``keep_registration=True`` leaves the registration fee marked as waived and only
    clears the annual dues, so the member is asked to renew rather than to register
    from scratch.
    """
    membership.is_free_membership = False
    membership.free_membership_granted_at = None
    membership.annual_dues_paid_for_year = None
    membership.subscription_start_date = None
    membership.subscription_end_date = None
    membership.last_annual_dues_payment_date = None

    if not keep_registration:
        # Only clear registration if it was never actually paid for.
        has_paid_registration = membership.payments.filter(
            payment_purpose='registration', status='successful'
        ).exists()
        if not has_paid_registration:
            membership.registration_paid = False
            membership.registration_payment_date = None

    membership.status = 'pending'
    membership.save()
    return membership


def ensure_membership_for_user(user, membership_type=None):
    """
    Make sure ``user`` has a membership that reflects the current registration mode.

    In free mode this grants (or renews) a free membership. In paid mode it only
    guarantees that a Membership row exists so the payment flow has something to
    attach to.
    """
    from .models import Membership

    if is_free_registration_mode():
        return grant_free_membership(user, membership_type=membership_type)

    membership, _ = Membership.objects.get_or_create(
        member=user,
        defaults={
            'status': 'pending',
            **({'membership_type': membership_type} if membership_type else {}),
        }
    )
    if membership_type and membership.membership_type != membership_type:
        membership.membership_type = membership_type
        membership.save()
    return membership


# ─── Organization memberships ────────────────────────────────────────────────
#
# Membership is sold to organizations. The person who signs an organization up is
# its admin (UserProfile.is_partner_admin): they pay for the organization and can
# add up to MAX_ORGANIZATION_MEMBERS - 1 colleagues. Every member keeps their own
# Membership row (for their certificate and ID card), and payment state is copied
# from the payer to the rest of the organization.

# Payment-state fields shared by everyone in an organization.
SHARED_MEMBERSHIP_FIELDS = [
    'status', 'registration_paid', 'registration_payment_date',
    'is_free_membership', 'free_membership_granted_at',
    'subscription_year', 'annual_dues_paid_for_year',
    'subscription_start_date', 'subscription_end_date',
    'last_annual_dues_payment_date',
]


def get_billing_organization(user):
    """
    The organization ``user`` is billed through, or None.

    Only organizations with a membership category are billed as an organization;
    users of uncategorized (legacy) organizations keep paying as individuals.
    """
    profile = getattr(user, 'profile', None)
    org = getattr(profile, 'partner_organization', None)
    if org and org.has_membership_category:
        return org
    return None


@dataclass
class MembershipFee:
    """What ``user`` pays for one kind of payment, wherever the price is configured."""
    price: object
    label: str
    code: str
    description: str = ''


def get_membership_fee(user, payment_type):
    """
    The fee ``user`` pays for ``payment_type`` ('registration' or 'annual_dues'), or None.

    Organizations pay what their Membership Type sets. Legacy individual members
    pay the active individual rate in Membership Pricing.
    """
    from .models import MembershipPricing

    org = get_billing_organization(user)
    if org:
        membership_type = org.membership_category
        return MembershipFee(
            price=membership_type.fee_for(payment_type),
            label=str(membership_type),
            code=membership_type.code,
            description=membership_type.description,
        )

    pricing = MembershipPricing.objects.filter(
        membership_type='individual', payment_type=payment_type, is_active=True,
    ).first()
    if pricing is None:
        return None
    return MembershipFee(
        price=pricing.price,
        label=pricing.get_membership_type_display(),
        code='individual',
        description=pricing.description,
    )


def can_pay_for_membership(user):
    """Only an organization's admin pays for it; legacy individuals pay for themselves."""
    if get_billing_organization(user) is None:
        return True
    return user.profile.is_partner_admin


def get_organization_admins(org):
    return [p.user for p in org.member_profiles() if p.is_partner_admin]


def sync_organization_membership(source_membership):
    """
    Copy ``source_membership``'s payment state to everyone else in its organization.

    Access suspension is per person and is not copied.
    """
    from .models import Membership

    org = get_billing_organization(source_membership.member)
    if org is None:
        return

    for profile in org.member_profiles().exclude(user=source_membership.member):
        membership, _ = Membership.objects.get_or_create(member=profile.user)
        for field in SHARED_MEMBERSHIP_FIELDS:
            setattr(membership, field, getattr(source_membership, field))
        membership.membership_type = 'organization'
        membership.save()


def copy_organization_membership_to(user):
    """Give a newly added member the membership their organization already holds."""
    from .models import Membership

    org = get_billing_organization(user)
    if org is None:
        return None

    source = (
        Membership.objects
        .filter(member__profile__partner_organization=org, member__profile__is_partner_admin=True)
        .exclude(member=user)
        .first()
    )
    membership, _ = Membership.objects.get_or_create(
        member=user, defaults={'membership_type': 'organization', 'status': 'pending'},
    )
    if source:
        for field in SHARED_MEMBERSHIP_FIELDS:
            setattr(membership, field, getattr(source, field))
    membership.membership_type = 'organization'
    membership.save()
    return membership


# ─── Registration management ─────────────────────────────────────────────────
#
# Staff settle payments that didn't complete on their own, from the registration
# portal. Marking a payment successful goes through the usual Payment signal, which
# updates the membership, copies it to the rest of the organization and emails the
# receipt, so a manual approval has the same effect as a Paystack callback.

# Paystack marks a payment failed when it can't confirm it, even if it was only
# unreachable at the time, so failed payments can still be settled.
REVIEWABLE_STATUSES = ('pending', 'processing', 'failed')


class PaymentReviewError(Exception):
    """A payment can't be settled; the message is shown to the staff member."""


def registrations():
    """
    One membership per registration: an organization's admin or a legacy individual.

    An organization's other members share its admin's membership, so they aren't
    listed separately. Staff accounts and closed accounts aren't registrations.
    """
    from .models import Membership

    return Membership.objects.filter(member__is_active=True, member__is_staff=False).exclude(
        member__profile__partner_organization__membership_category__isnull=False,
        member__profile__is_partner_admin=False,
    )


def open_payments_to_review():
    """
    Unfinished payments that would still change something if settled.

    A payment left pending after the member paid another way (say, they clicked Pay
    twice) has nothing left to settle, so it doesn't wait in the queue.
    """
    from .models import Payment

    return Payment.objects.filter(status__in=('pending', 'processing')).exclude(
        payment_purpose='registration', membership__registration_paid=True,
    ).exclude(
        payment_purpose='annual_dues', subscription_year__lte=F('membership__annual_dues_paid_for_year'),
    )


def has_payment_to_review():
    return Exists(open_payments_to_review().filter(membership=OuterRef('pk')))


def approval_problem(payment):
    """Why ``payment`` can't be settled, or None. Settling it would overwrite what the member already holds."""
    membership = payment.membership
    if payment.payment_purpose == 'registration':
        if membership.registration_paid:
            return 'The registration fee is already settled.'
        return None
    if not membership.registration_paid:
        return 'The registration fee has to be settled before annual dues.'
    paid_through = membership.annual_dues_paid_for_year
    if paid_through and payment.subscription_year and payment.subscription_year <= paid_through:
        return f'Annual dues are already settled through {paid_through}.'
    return None


def _settle_payment(payment, staff_user, note, method=None, gateway_data=None):
    """Mark ``payment`` successful under a lock, so two people can't settle it at once."""
    from .models import Payment

    with transaction.atomic():
        locked = Payment.objects.select_for_update().select_related('membership').get(pk=payment.pk)
        if locked.status not in REVIEWABLE_STATUSES:
            raise PaymentReviewError(f'This payment is already {locked.get_status_display().lower()}.')
        problem = approval_problem(locked)
        if problem:
            raise PaymentReviewError(problem)

        locked.status = 'successful'
        locked.paid_at = timezone.now()
        locked.reviewed_by = staff_user
        locked.reviewed_at = timezone.now()
        locked.review_note = note
        if method:
            locked.payment_method = method
        if gateway_data is not None:
            locked.gateway_response = gateway_data
        if locked.payment_purpose == 'annual_dues' and not locked.subscription_year:
            locked.subscription_year = date.today().year
        locked.save()

    logger.info("%s settled payment %s: %s", staff_user.get_username(), locked.payment_id, note)
    return locked


def approve_payment(payment, staff_user, note, method=None):
    """Staff confirm they've seen the money, for a payment that didn't settle by itself."""
    return _settle_payment(payment, staff_user, note, method=method)


def check_payment_with_paystack(payment, staff_user):
    """
    Ask Paystack about ``payment`` and settle it if Paystack has the money.

    Returns (settled, message). Unless Paystack confirms the full amount the payment
    is left as it is, so a Paystack outage or short payment never changes anything.
    """
    from .paystack_service import PaystackService

    if payment.status not in REVIEWABLE_STATUSES:
        raise PaymentReviewError(f'This payment is already {payment.get_status_display().lower()}.')
    if not payment.paystack_reference:
        raise PaymentReviewError('This payment has no Paystack reference to check.')

    response = PaystackService().verify_transaction(payment.paystack_reference)
    if not response.get('status'):
        return False, (
            "Paystack couldn't confirm this payment, so nothing was changed. "
            "Try again later, or approve it manually once you've seen the money."
        )

    data = response.get('data') or {}
    if data.get('status') != 'success':
        return False, f"Paystack reports this payment as “{data.get('status', 'unknown')}”, so no money has been received."
    if not payment.is_covered_by_gateway(data):
        return False, (
            f"Paystack received only {int(data.get('amount') or 0) / 100:,.2f} {data.get('currency', '')} "
            f"against {payment.formatted_amount}, so the payment was not settled."
        )

    _settle_payment(payment, staff_user, 'Confirmed with Paystack.', gateway_data=data)
    return True, 'Paystack confirmed the payment.'


def close_payment(payment, staff_user, note):
    """Close a payment that was never made. It stays reviewable, in case that turns out to be wrong."""
    from .models import Payment

    with transaction.atomic():
        locked = Payment.objects.select_for_update().get(pk=payment.pk)
        if locked.status not in REVIEWABLE_STATUSES:
            raise PaymentReviewError(f'This payment is already {locked.get_status_display().lower()}.')
        locked.status = 'failed'
        locked.reviewed_by = staff_user
        locked.reviewed_at = timezone.now()
        locked.review_note = note
        locked.save()
    logger.info("%s closed payment %s: %s", staff_user.get_username(), locked.payment_id, note)
    return locked


def record_offline_payment(membership, staff_user, purpose, year, amount, method, note):
    """Add and settle a payment that was made outside Paystack and so has no record yet."""
    from .models import Payment

    with transaction.atomic():
        payment = Payment.objects.create(
            membership=membership,
            amount=amount,
            payment_method=method,
            payment_purpose=purpose,
            subscription_year=year if purpose == 'annual_dues' else None,
            description=f"{dict(Payment.PAYMENT_PURPOSE_CHOICES)[purpose]} - recorded by staff",
        )
        return _settle_payment(payment, staff_user, note)


def set_registration_suspended(membership, suspended, reason=''):
    """Suspend or restore everyone a registration covers."""
    from .models import Membership

    org = get_billing_organization(membership.member)
    people = (
        Membership.objects.filter(member__profile__partner_organization=org)
        if org else Membership.objects.filter(pk=membership.pk)
    )
    for person in people:
        person.access_suspended = suspended
        person.access_suspended_reason = reason
        person.save()
