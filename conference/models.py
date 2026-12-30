import uuid
from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.utils.text import slugify


class Conference(models.Model):
    """The main conference event"""
    name = models.CharField(max_length=200, default="AKILIMO International Conference 2026")
    slug = models.SlugField(unique=True, blank=True)
    theme = models.CharField(max_length=300)
    tagline = models.CharField(max_length=300, blank=True)
    edition = models.CharField(max_length=50, blank=True, help_text="e.g., '1st', '2nd'")

    start_date = models.DateField()
    end_date = models.DateField()
    venue = models.CharField(max_length=300)
    city = models.CharField(max_length=100, default="Abuja")
    state = models.CharField(max_length=100, default="FCT")
    country = models.CharField(max_length=100, default="Nigeria")

    description = models.TextField(help_text="Conference overview paragraph")
    objectives = models.TextField(blank=True, help_text="One objective per line")
    expected_outcomes = models.TextField(blank=True, help_text="One outcome per line")
    target_audience = models.TextField(blank=True, help_text="Who should attend")
    key_focus_areas = models.TextField(blank=True, help_text="One focus area per line")

    hero_image = models.ImageField(upload_to='conference/hero/', blank=True, null=True)
    banner_image = models.ImageField(upload_to='conference/banners/', blank=True, null=True)
    organizer_logo = models.ImageField(upload_to='conference/logos/', blank=True, null=True)

    abstract_submission_open = models.BooleanField(default=True)
    abstract_deadline = models.DateField(null=True, blank=True)
    registration_open = models.BooleanField(default=True)
    registration_deadline = models.DateField(null=True, blank=True)
    early_bird_deadline = models.DateField(null=True, blank=True)
    notification_date = models.DateField(null=True, blank=True, help_text="Date authors are notified")
    final_paper_deadline = models.DateField(null=True, blank=True)

    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=30, blank=True)
    website_url = models.URLField(blank=True)

    # Sponsorship / exhibition enquiries and payment details. These were
    # previously hard-coded into four templates.
    sponsorship_contact_email = models.EmailField(
        blank=True,
        help_text="Where sponsorship and exhibition enquiries should go"
    )
    bank_account_name = models.CharField(
        max_length=200, blank=True,
        help_text="Account name shown for bank transfers"
    )
    bank_account_number = models.CharField(max_length=30, blank=True)
    bank_name = models.CharField(max_length=120, blank=True, help_text="e.g. Sterling Bank")

    # Secret token embedded in the private stakeholder registration link.
    # Stakeholders register through /register/stakeholder/<token>/ where no fees
    # are shown and no payment is taken. Reset this to invalidate any link
    # already shared.
    stakeholder_access_token = models.UUIDField(default=uuid.uuid4, editable=False)

    # ─── Hero stats overrides ────────────────────────────────────────────────
    # The stats bar on the landing page normally shows live counts. Early on
    # those numbers are small and discourage people from registering, so each
    # one can be overridden manually here. Leave a field blank to show the
    # real, live count.
    display_registrations = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="Override the 'Registered' number on the landing page. Blank = show the real count."
    )
    display_abstracts = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="Override the 'Abstracts' number. Blank = show the real count."
    )
    display_speakers = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="Override the 'Speakers' number. Blank = show the real count."
    )
    display_sub_themes = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="Override the 'Sub-Themes' number. Blank = show the real count."
    )
    display_days = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="Override the 'Days' number. Blank = calculate it from the start and end dates."
    )

    # ─── Attendance mode & venue capacity ────────────────────────────────────
    # In-person and virtual registration open and close independently, so
    # in-person sign-ups can stop once the venue is full while virtual
    # registration carries on. The fee is the same for both.
    physical_registration_open = models.BooleanField(
        default=True,
        help_text="Untick to stop new in-person registrations (e.g. when the venue is full).",
    )
    virtual_registration_open = models.BooleanField(
        default=False,
        help_text="Allow people to register to attend online. The fee is the same as in person.",
    )
    physical_capacity = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="Venue capacity. In-person registration closes automatically once this many "
                  "in-person places are taken. Blank = no limit.",
    )
    attendance_confirmation_deadline = models.DateField(
        null=True, blank=True,
        help_text="Date participants must confirm physical attendance by (shown in the confirmation email).",
    )
    virtual_join_url = models.URLField(
        max_length=500, blank=True,
        help_text="Link virtual attendees use to join (Zoom, Teams, YouTube…). Emailed only to paid virtual attendees.",
    )
    virtual_join_details = models.TextField(
        blank=True,
        help_text="Optional extra joining details shown under the link, e.g. meeting ID, passcode, session times.",
    )

    is_active = models.BooleanField(default=True, help_text="The currently featured conference")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-start_date']
        verbose_name = "Conference"
        verbose_name_plural = "Conferences"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    # ─── Attendance mode & capacity ──────────────────────────────────────────

    def physical_places_taken(self):
        """In-person places held: every in-person registration that isn't
        failed or cancelled (pending ones included, so unpaid bank transfers
        can't push the venue over capacity) and hasn't said it won't attend."""
        return (
            self.registrations
            .filter(attendance_mode='physical')
            .exclude(payment_status__in=['failed', 'cancelled'])
            .exclude(attendance_response='not_attending')
            .count()
        )

    def physical_is_full(self):
        return self.physical_capacity is not None and self.physical_places_taken() >= self.physical_capacity

    def physical_registration_available(self):
        return self.physical_registration_open and not self.physical_is_full()

    def open_attendance_modes(self):
        """Attendance modes new registrants can currently choose."""
        modes = []
        if self.physical_registration_available():
            modes.append('physical')
        if self.virtual_registration_open:
            modes.append('virtual')
        return modes

    def get_objectives_list(self):
        return [o.strip() for o in self.objectives.split('\n') if o.strip()]

    def get_outcomes_list(self):
        return [o.strip() for o in self.expected_outcomes.split('\n') if o.strip()]

    def get_focus_areas_list(self):
        return [f.strip() for f in self.key_focus_areas.split('\n') if f.strip()]

    # ─── Stats shown on the landing page ─────────────────────────────────────
    # Each returns the manual override when one is set, otherwise the live
    # figure. `registrations`/`abstracts` are counted in the view (they depend
    # on payment status), so they are passed in.

    def stat_registrations(self, live_count):
        return self.display_registrations if self.display_registrations is not None else live_count

    def stat_abstracts(self, live_count):
        return self.display_abstracts if self.display_abstracts is not None else live_count

    def stat_speakers(self):
        if self.display_speakers is not None:
            return self.display_speakers
        return self.speakers.filter(is_active=True).count()

    def stat_sub_themes(self):
        if self.display_sub_themes is not None:
            return self.display_sub_themes
        return self.sub_themes.filter(is_active=True).count()

    def stat_days(self):
        if self.display_days is not None:
            return self.display_days
        if self.start_date and self.end_date:
            return (self.end_date - self.start_date).days + 1
        return 1

    @property
    def days_until(self):
        delta = self.start_date - timezone.now().date()
        return max(delta.days, 0)

    @property
    def is_upcoming(self):
        return self.start_date > timezone.now().date()

    @property
    def has_ended(self):
        return self.end_date < timezone.now().date()

    @property
    def is_ongoing(self):
        today = timezone.now().date()
        return self.start_date <= today <= self.end_date


class SubTheme(models.Model):
    """Conference sub-themes"""
    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='sub_themes')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, blank=True, help_text="Bootstrap icon class")
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order']
        verbose_name = "Sub-Theme"
        verbose_name_plural = "Sub-Themes"

    def __str__(self):
        return self.title


class Speaker(models.Model):
    """Conference speakers"""
    SPEAKER_TYPE_CHOICES = [
        ('keynote', 'Keynote Speaker'),
        ('invited', 'Invited Speaker'),
        ('panelist', 'Panelist'),
        ('presenter', 'Paper Presenter'),
        ('moderator', 'Moderator'),
    ]

    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='speakers')
    full_name = models.CharField(max_length=200)
    organization = models.CharField(max_length=200)
    position = models.CharField(max_length=200)
    speaker_type = models.CharField(max_length=20, choices=SPEAKER_TYPE_CHOICES, default='invited')
    topic = models.CharField(max_length=300, blank=True)
    bio = models.TextField(help_text="100–150 word professional bio")
    photo = models.ImageField(upload_to='conference/speakers/', blank=True, null=True)
    email = models.EmailField(blank=True)
    linkedin_url = models.URLField(blank=True)
    twitter_url = models.URLField(blank=True)

    is_featured = models.BooleanField(default=False, help_text="Show on landing page preview")
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-speaker_type', 'order', 'full_name']
        verbose_name = "Speaker"
        verbose_name_plural = "Speakers"

    def __str__(self):
        return f"{self.full_name} — {self.get_speaker_type_display()}"


class AbstractThematicArea(models.Model):
    """Thematic areas for abstract submissions"""
    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='thematic_areas')
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order']
        verbose_name = "Thematic Area"
        verbose_name_plural = "Thematic Areas"

    def __str__(self):
        return self.name


class AbstractSubmission(models.Model):
    """Abstract submissions from authors"""
    STATUS_CHOICES = [
        ('pending', 'Pending Review'),
        ('under_review', 'Under Review'),
        ('revision_required', 'Revision Required'),
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
    ]

    PRESENTATION_FORMAT_CHOICES = [
        ('oral', 'Oral Presentation'),
        ('poster', 'Poster Presentation'),
        ('either', 'Either'),
    ]

    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='abstracts')
    reference_number = models.CharField(max_length=20, unique=True, blank=True)

    # Author information
    author_name = models.CharField(max_length=200, verbose_name="Presenting Author Full Name")
    co_authors = models.CharField(max_length=500, blank=True, verbose_name="Co-Author(s)", help_text="Separate names with semicolons")
    institution = models.CharField(max_length=300, verbose_name="Institution / Organization")
    email = models.EmailField(verbose_name="Email Address")
    phone = models.CharField(max_length=30, blank=True)

    # Abstract content
    title = models.CharField(max_length=400, verbose_name="Abstract Title")
    thematic_area = models.ForeignKey(AbstractThematicArea, on_delete=models.SET_NULL, null=True)
    abstract_text = models.TextField(verbose_name="Abstract Body", help_text="Max 300 words. Structure: Introduction, Methodology, Results/Findings, Conclusion.")
    keywords = models.CharField(max_length=300, help_text="3–5 keywords, comma-separated")
    presentation_format = models.CharField(max_length=10, choices=PRESENTATION_FORMAT_CHOICES, default='either')
    abstract_file = models.FileField(upload_to='conference/abstracts/', blank=True, null=True, help_text="Optional: upload Word/PDF version")

    # Review
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    reviewer_notes = models.TextField(blank=True, help_text="Internal reviewer comments")
    score = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)

    # Consent
    declaration = models.BooleanField(default=False, verbose_name="I declare this is my original work and has not been submitted elsewhere")

    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-submitted_at']
        verbose_name = "Abstract Submission"
        verbose_name_plural = "Abstract Submissions"

    def __str__(self):
        return f"[{self.reference_number}] {self.title[:60]}"

    def save(self, *args, **kwargs):
        if not self.reference_number:
            year = timezone.now().year
            count = AbstractSubmission.objects.filter(conference=self.conference).count() + 1
            self.reference_number = f"ANC{year}-{count:04d}"
        super().save(*args, **kwargs)

    def word_count(self):
        return len(self.abstract_text.split())


class RegistrationCategory(models.Model):
    """Participant registration tiers"""
    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='registration_categories')
    name = models.CharField(max_length=100, help_text="e.g., Researcher, Farmer, Student")
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, blank=True, help_text="Bootstrap icon class")
    fee = models.DecimalField(max_digits=10, decimal_places=2, help_text="Regular fee in Naira")
    early_bird_fee = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, help_text="Early bird fee (if different)")
    includes = models.TextField(blank=True, help_text="What's included — one item per line")
    max_slots = models.PositiveIntegerField(null=True, blank=True, help_text="Leave blank for unlimited")
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order', 'fee']
        verbose_name = "Registration Category"
        verbose_name_plural = "Registration Categories"

    def __str__(self):
        return f"{self.name} — ₦{self.fee:,.0f}"

    def get_includes_list(self):
        return [i.strip() for i in self.includes.split('\n') if i.strip()]

    def current_fee(self, conference):
        """Return early bird fee if within deadline, else regular fee"""
        if self.early_bird_fee and conference.early_bird_deadline:
            if timezone.now().date() <= conference.early_bird_deadline:
                return self.early_bird_fee
        return self.fee

    @property
    def slots_available(self):
        if self.max_slots is None:
            return None
        taken = self.registrations.filter(payment_status='confirmed').count()
        return max(self.max_slots - taken, 0)


def _next_id_number(model, field, prefix):
    """One more than the highest numeric suffix among ``field`` values that
    start with ``prefix`` (1 if there are none)."""
    highest = 0
    for value in model.objects.filter(**{f'{field}__startswith': prefix}).values_list(field, flat=True):
        suffix = value[len(prefix):]
        if suffix.isdigit():
            highest = max(highest, int(suffix))
    return highest + 1


ATTENDANCE_TOKEN_SALT = 'conference.attendance-confirmation'


class Registration(models.Model):
    """Conference participant registration"""
    PAYMENT_STATUS_CHOICES = [
        ('pending', 'Pending Payment'),
        ('processing', 'Processing'),
        ('confirmed', 'Confirmed'),
        ('failed', 'Payment Failed'),
        ('cancelled', 'Cancelled'),
        ('waived', 'Fee Waived'),
    ]

    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='registrations')
    category = models.ForeignKey(RegistrationCategory, on_delete=models.PROTECT, related_name='registrations')

    # Ticket
    ticket_id = models.CharField(max_length=20, unique=True, blank=True)

    # Participant info
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=30)
    organization = models.CharField(max_length=300)
    position = models.CharField(max_length=200, blank=True)
    state_of_origin = models.CharField(max_length=100, blank=True)
    dietary_requirements = models.CharField(max_length=200, blank=True, help_text="e.g., Vegetarian, Halal, None")
    t_shirt_size = models.CharField(max_length=5, blank=True, choices=[
        ('XS','XS'),('S','S'),('M','M'),('L','L'),('XL','XL'),
        ('XXL','XXL'),('XXXL','XXXL'),('X4L','X4L'),
    ])
    abstract_reference = models.CharField(max_length=20, blank=True, help_text="If you submitted an abstract, enter your reference number")

    # Payment
    PAYMENT_METHOD_CHOICES = [
        ('paystack', 'Pay Online (Paystack)'),
        ('manual', 'Bank Transfer'),
    ]
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    is_stakeholder = models.BooleanField(
        default=False,
        help_text="Complimentary stakeholder registration — captured via the "
                  "private stakeholder link, with no fee charged.",
    )
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default='paystack')
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    paystack_reference = models.CharField(max_length=100, blank=True)
    paystack_transaction_id = models.CharField(max_length=100, blank=True)
    payment_date = models.DateTimeField(null=True, blank=True)
    confirmation_email_sent = models.BooleanField(
        default=False,
        help_text="Whether the full confirmation (receipt + welcome) has been sent",
    )
    receipt_email_sent = models.BooleanField(
        default=False,
        help_text="Whether the payment receipt email specifically has been sent",
    )

    # Consent
    terms_accepted = models.BooleanField(default=False)

    # Attendance
    ATTENDANCE_MODE_CHOICES = [
        ('physical', 'In person'),
        ('virtual', 'Virtual'),
    ]
    ATTENDANCE_RESPONSE_CHOICES = [
        ('physical', 'Will attend in person'),
        ('virtual', 'Will join virtually instead'),
        ('not_attending', 'Will not attend'),
    ]
    attendance_mode = models.CharField(max_length=10, choices=ATTENDANCE_MODE_CHOICES, default='physical')
    attendance_response = models.CharField(
        max_length=15, choices=ATTENDANCE_RESPONSE_CHOICES, blank=True,
        help_text="The participant's answer to the physical attendance confirmation email. Blank = no answer yet.",
    )
    attendance_responded_at = models.DateTimeField(null=True, blank=True)
    attendance_email_sent_at = models.DateTimeField(
        null=True, blank=True,
        help_text="When the physical attendance confirmation email was last sent",
    )
    virtual_link_sent_at = models.DateTimeField(
        null=True, blank=True,
        help_text="When the virtual joining link was last emailed",
    )

    registered_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    checked_in = models.BooleanField(default=False, verbose_name="Accredited")
    checked_in_at = models.DateTimeField(null=True, blank=True, verbose_name="Accredited at")

    class Meta:
        ordering = ['-registered_at']
        verbose_name = "Registration"
        verbose_name_plural = "Registrations"

    def __str__(self):
        return f"[{self.ticket_id}] {self.full_name} — {self.category.name}"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    #: Payment states that entitle the participant to an attendance ticket.
    TICKET_VALID_STATUSES = ('confirmed', 'waived')

    @property
    def is_paid(self):
        """True once the fee has actually been received (or formally waived)."""
        return self.payment_status in self.TICKET_VALID_STATUSES

    @property
    def ticket_issued(self):
        """
        Whether this registration is entitled to an attendance ticket.

        A ticket must never be shown, printed, emailed or verified until the
        payment behind it is confirmed — a pending bank transfer is not proof
        of payment. Complimentary stakeholder places ('waived') are ticketed
        because there is no fee to collect.
        """
        return self.is_paid

    @property
    def holds_physical_place(self):
        return self.attendance_mode == 'physical' and self.attendance_response != 'not_attending'

    @property
    def accreditation_issue(self):
        """Why this person shouldn't be admitted to the venue, or '' if they can be."""
        if not self.is_paid:
            return "Payment not confirmed"
        if self.attendance_mode == 'virtual':
            return "Registered for virtual attendance"
        if self.attendance_response == 'not_attending':
            return "Said they will not attend"
        return ''

    def attendance_confirmation_path(self):
        """Personal link to the physical attendance confirmation form."""
        from django.core import signing
        from django.urls import reverse
        token = signing.dumps(self.pk, salt=ATTENDANCE_TOKEN_SALT)
        return reverse('conference:attendance_confirm', args=[token])

    def save(self, *args, **kwargs):
        if not self.ticket_id:
            # Next number after the highest existing ID (not a row count), so
            # deleted registrations can't cause a duplicate ticket_id.
            prefix = f"ANC{timezone.now().year}-T"
            self.ticket_id = f"{prefix}{_next_id_number(Registration, 'ticket_id', prefix):05d}"
        super().save(*args, **kwargs)


class ProgramDay(models.Model):
    """A day within the conference program"""
    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='program_days')
    date = models.DateField()
    title = models.CharField(max_length=200, help_text="e.g., 'Day 1 — Opening & Keynotes'")
    theme = models.CharField(max_length=300, blank=True, help_text="Focus theme for the day")
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order', 'date']
        verbose_name = "Program Day"
        verbose_name_plural = "Program Days"

    def __str__(self):
        return f"{self.title} ({self.date})"


class ProgramSession(models.Model):
    """A session within a program day"""
    SESSION_TYPE_CHOICES = [
        ('opening', 'Opening Ceremony'),
        ('keynote', 'Keynote Address'),
        ('panel', 'Panel Discussion'),
        ('technical', 'Technical Session'),
        ('workshop', 'Workshop'),
        ('poster', 'Poster Session'),
        ('networking', 'Networking / Exhibition'),
        ('break', 'Break / Refreshment'),
        ('lunch', 'Lunch'),
        ('closing', 'Closing Ceremony'),
        ('cultural', 'Cultural Programme'),
        ('excursion', 'Field Excursion'),
    ]

    day = models.ForeignKey(ProgramDay, on_delete=models.CASCADE, related_name='sessions')
    title = models.CharField(max_length=300)
    session_type = models.CharField(max_length=20, choices=SESSION_TYPE_CHOICES, default='technical')
    start_time = models.TimeField()
    end_time = models.TimeField()
    venue = models.CharField(max_length=200, blank=True, help_text="Room / hall name")
    description = models.TextField(blank=True)
    speakers = models.ManyToManyField(Speaker, blank=True, related_name='sessions')
    moderator = models.CharField(max_length=200, blank=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order', 'start_time']
        verbose_name = "Program Session"
        verbose_name_plural = "Program Sessions"

    def __str__(self):
        return f"{self.start_time.strftime('%H:%M')} — {self.title}"

    @property
    def is_break(self):
        return self.session_type in ('break', 'lunch')


class Sponsor(models.Model):
    """Conference sponsors"""
    TIER_CHOICES = [
        ('platinum', 'Platinum'),
        ('gold', 'Gold'),
        ('silver', 'Silver'),
        ('bronze', 'Bronze'),
        ('partner', 'Supporting Partner'),
        ('media', 'Media Partner'),
    ]

    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='sponsors')
    name = models.CharField(max_length=200)
    logo = models.ImageField(upload_to='conference/sponsors/', blank=True, null=True)
    website_url = models.URLField(blank=True)
    tier = models.CharField(max_length=20, choices=TIER_CHOICES, default='bronze')
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['tier', 'order']
        verbose_name = "Sponsor"
        verbose_name_plural = "Sponsors"

    def __str__(self):
        return f"{self.name} ({self.get_tier_display()})"


class KeyMessage(models.Model):
    """Key messages and talking points"""
    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='key_messages')
    message = models.TextField()
    source = models.CharField(max_length=200, blank=True, help_text="Attribution e.g. 'Executive Director'")
    is_quote = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order']
        verbose_name = "Key Message"
        verbose_name_plural = "Key Messages"

    def __str__(self):
        return self.message[:80]


class LOCMember(models.Model):
    """Local Organising Committee member shown on the conference home page."""
    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='loc_members')
    full_name = models.CharField(max_length=200)
    position = models.CharField(max_length=200, help_text="Role on the committee, e.g. 'Chairperson'")
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order', 'full_name']
        verbose_name = "LOC Member"
        verbose_name_plural = "LOC Members"

    def __str__(self):
        return f"{self.full_name} — {self.position}"


class ExhibitorPackage(models.Model):
    """Exhibition / sponsorship package an exhibitor can purchase."""
    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='exhibitor_packages')
    name = models.CharField(max_length=150, help_text="e.g., Standard Booth, Premium Booth")
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, blank=True, help_text="Bootstrap icon class")
    price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Package price in Naira")
    space_structure = models.CharField(
        max_length=300, blank=True,
        help_text="Booth size and structure, e.g. '2m x 2m booth; 2m x 2m backwall with demarcation sides'"
    )
    perks = models.TextField(blank=True, help_text="What's included — one item per line")
    max_slots = models.PositiveIntegerField(null=True, blank=True, help_text="Leave blank for unlimited")
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order', 'price']
        verbose_name = "Exhibitor Package"
        verbose_name_plural = "Exhibitor Packages"

    def __str__(self):
        return f"{self.name} — ₦{self.price:,.0f}"

    def get_perks_list(self):
        return [p.strip() for p in self.perks.split('\n') if p.strip()]

    @property
    def slots_available(self):
        if self.max_slots is None:
            return None
        taken = self.exhibitors.filter(payment_status='confirmed').count()
        return max(self.max_slots - taken, 0)


class SponsorshipBenefit(models.Model):
    """
    One row of the sponsorship comparison table, e.g. "Exhibition Booth".

    The benefits are rows and the packages are columns; what each package
    offers for a given benefit lives on SponsorshipPackageBenefit.
    """
    conference = models.ForeignKey(
        Conference, on_delete=models.CASCADE, related_name='sponsorship_benefits'
    )
    label = models.CharField(max_length=150, help_text="e.g. Speaking Opportunity")
    description = models.CharField(
        max_length=300, blank=True,
        help_text="Optional clarification shown under the row label"
    )
    order = models.PositiveIntegerField(default=0, help_text="Row order (0 = first)")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order', 'label']
        verbose_name = "Sponsorship Benefit (table row)"
        verbose_name_plural = "Sponsorship Benefits (table rows)"
        unique_together = ['conference', 'label']

    def __str__(self):
        return self.label


class SponsorshipPackage(models.Model):
    """
    A sponsorship tier on offer, e.g. Diamond at NGN 10,000,000.

    Distinct from ``Sponsor``, which records organisations that have actually
    sponsored. This is the package being sold.
    """
    conference = models.ForeignKey(
        Conference, on_delete=models.CASCADE, related_name='sponsorship_packages'
    )
    name = models.CharField(max_length=100, help_text="e.g. Diamond, Platinum, Gold")
    position = models.CharField(
        max_length=200, blank=True,
        help_text="Sponsorship position, e.g. 'Exclusive Conference Presented By'"
    )

    price = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        help_text="Price in Naira. Leave blank when the tier is a range - use Price display instead."
    )
    price_display = models.CharField(
        max_length=100, blank=True,
        help_text="Overrides the formatted price, for ranges such as 'NGN 50,000 - NGN 500,000'"
    )

    accent_color = models.CharField(
        max_length=7, blank=True, default='',
        help_text="Hex colour for the column header, e.g. #B9F2FF. Falls back to the conference green."
    )
    is_featured = models.BooleanField(
        default=False, help_text="Highlight this column as the recommended tier"
    )
    order = models.PositiveIntegerField(default=0, help_text="Column order (0 = first)")
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order', '-price']
        verbose_name = "Sponsorship Package"
        verbose_name_plural = "Sponsorship Packages"
        unique_together = ['conference', 'name']

    def __str__(self):
        return f"{self.name} - {self.display_price}"

    @property
    def display_price(self):
        """
        Price as shown on the page: the override if set, else the amount.

        Stored text stays ASCII ("NGN 50,000") because the production database
        is not yet utf8mb4, but the naira sign is the house style everywhere
        else on the site - so it is substituted at render time, never saved.
        """
        if self.price_display:
            return self.price_display.replace('NGN ', '\u20a6').replace('NGN', '\u20a6')
        if self.price is not None:
            return f"\u20a6{self.price:,.0f}"
        return "On request"

    def benefit_map(self):
        """{benefit_id: value} for rendering this package's column."""
        return {pb.benefit_id: pb.value for pb in self.benefit_values.all()}


class SponsorshipPackageBenefit(models.Model):
    """What one package offers for one benefit - a single cell of the table."""
    package = models.ForeignKey(
        SponsorshipPackage, on_delete=models.CASCADE, related_name='benefit_values'
    )
    benefit = models.ForeignKey(
        SponsorshipBenefit, on_delete=models.CASCADE, related_name='package_values'
    )
    value = models.TextField(
        blank=True,
        help_text="What this package offers. Leave blank (or enter a dash) for 'not included'."
    )

    class Meta:
        ordering = ['benefit__order']
        verbose_name = "Sponsorship Benefit Value"
        verbose_name_plural = "Sponsorship Benefit Values"
        unique_together = ['package', 'benefit']

    def __str__(self):
        return f"{self.package.name} - {self.benefit.label}"

    @property
    def is_included(self):
        """False when the cell is blank or an explicit dash."""
        return bool(self.value.strip()) and self.value.strip() not in {'-', '--', '—', '–', 'N/A', 'n/a'}


class Exhibitor(models.Model):
    """An exhibitor who registers and pays for an exhibition package."""
    PAYMENT_STATUS_CHOICES = Registration.PAYMENT_STATUS_CHOICES
    PAYMENT_METHOD_CHOICES = Registration.PAYMENT_METHOD_CHOICES

    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='exhibitors')
    package = models.ForeignKey(ExhibitorPackage, on_delete=models.PROTECT, related_name='exhibitors')

    reference = models.CharField(max_length=20, unique=True, blank=True)
    access_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    # Exhibitor info
    company_name = models.CharField(max_length=200, verbose_name="Company / Organization")
    contact_name = models.CharField(max_length=200, verbose_name="Contact Person")
    email = models.EmailField()
    phone = models.CharField(max_length=30)
    website = models.URLField(blank=True)
    logo = models.ImageField(upload_to='conference/exhibitors/logos/', blank=True, null=True)

    # Payment
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default='paystack')
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    paystack_reference = models.CharField(max_length=100, blank=True)
    paystack_transaction_id = models.CharField(max_length=100, blank=True)
    payment_date = models.DateTimeField(null=True, blank=True)

    # Consent
    terms_accepted = models.BooleanField(default=False)

    registered_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-registered_at']
        verbose_name = "Exhibitor"
        verbose_name_plural = "Exhibitors"

    def __str__(self):
        return f"[{self.reference}] {self.company_name} — {self.package.name}"

    @property
    def is_confirmed(self):
        return self.payment_status == 'confirmed'

    def save(self, *args, **kwargs):
        if not self.reference:
            prefix = f"EXH{timezone.now().year}-"
            self.reference = f"{prefix}{_next_id_number(Exhibitor, 'reference', prefix):04d}"
        super().save(*args, **kwargs)


class ExhibitorShowcase(models.Model):
    """A product/item an approved exhibitor showcases for sale on the exhibitors page."""
    exhibitor = models.ForeignKey(Exhibitor, on_delete=models.CASCADE, related_name='showcase_items')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, help_text="Sale price in Naira (optional)")
    image = models.ImageField(upload_to='conference/exhibitors/')
    is_approved = models.BooleanField(default=False, help_text="Admin must approve before public display")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Exhibitor Showcase Item"
        verbose_name_plural = "Exhibitor Showcase Items"

    def __str__(self):
        return f"{self.title} ({self.exhibitor.company_name})"


class PaymentVerifier(models.Model):
    """A non-staff person allowed to access the Payment Verification page.

    Access is granted via a time-limited magic link emailed to ``email``.
    Untick ``is_active`` to revoke access immediately — any outstanding link
    and any active session for that email stops working.
    """
    name = models.CharField(max_length=200, blank=True, help_text="For your own reference")
    email = models.EmailField(unique=True, help_text="The link is sent here, and only this inbox can sign in")
    is_active = models.BooleanField(default=True, help_text="Untick to immediately revoke access")
    last_login_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name', 'email']
        verbose_name = "Payment Verifier"
        verbose_name_plural = "Payment Verifiers"

    def __str__(self):
        return self.name or self.email


class AccreditationOfficer(models.Model):
    """A person allowed to use the Accreditation page at the venue entrance.

    Separate from :class:`PaymentVerifier` so door staff can admit people
    without being able to confirm payments. Access is granted via a
    time-limited magic link emailed to ``email``; untick ``is_active`` to
    revoke it immediately, including any active session.
    """
    name = models.CharField(max_length=200, blank=True, help_text="For your own reference")
    email = models.EmailField(unique=True, help_text="The link is sent here, and only this inbox can sign in")
    is_active = models.BooleanField(default=True, help_text="Untick to immediately revoke access")
    last_login_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name', 'email']
        verbose_name = "Accreditation Officer"
        verbose_name_plural = "Accreditation Officers"

    def __str__(self):
        return self.name or self.email


class AbstractReviewer(models.Model):
    """A non-staff person allowed to view the Abstract Review page.

    Admins add an email here as an exception; on saving, that address is
    emailed a time-limited magic link that opens the abstracts listing.
    Untick ``is_active`` to revoke access immediately — any outstanding link
    and any active session for that email stops working.
    """
    name = models.CharField(max_length=200, blank=True, help_text="For your own reference")
    email = models.EmailField(unique=True, help_text="The access link is emailed here")
    access_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False,
                                    help_text="Permanent token embedded in this reviewer's access link")
    is_active = models.BooleanField(default=True, help_text="Untick to immediately revoke access")
    last_login_at = models.DateTimeField(null=True, blank=True)
    link_sent_at = models.DateTimeField(null=True, blank=True, help_text="When the most recent access link was emailed")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name', 'email']
        verbose_name = "Abstract Reviewer"
        verbose_name_plural = "Abstract Reviewers"

    def __str__(self):
        return self.name or self.email


class ContentBlock(models.Model):
    """Stores inline-editable text blocks for frontend editing."""
    key = models.CharField(max_length=200, unique=True, db_index=True)
    content = models.TextField()
    updated_by = models.ForeignKey(
        get_user_model(), on_delete=models.SET_NULL, null=True, blank=True
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['key']
        verbose_name = "Content Block"
        verbose_name_plural = "Content Blocks"

    def __str__(self):
        return self.key


class ContentImage(models.Model):
    """A photo staff have replaced from the page itself (see the editable_photo tag)."""
    key = models.CharField(
        max_length=200, unique=True,
        help_text="Which photo on the page this replaces. Delete this entry to bring the original back.",
    )
    image = models.ImageField(upload_to='content/')
    description = models.CharField(
        max_length=250, blank=True,
        help_text="What the photo shows, for people using screen readers.",
    )
    updated_by = models.ForeignKey(
        get_user_model(), on_delete=models.SET_NULL, null=True, blank=True
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['key']
        verbose_name = "Content Photo"
        verbose_name_plural = "Content Photos"

    def __str__(self):
        return self.key

    def save(self, *args, **kwargs):
        from website.images import prepare_photo
        # _committed is False only while a newly uploaded file awaits saving.
        if self.image and not self.image._committed:
            prepared, _ = prepare_photo(self.image)
            if prepared is not self.image:
                self.image = prepared
        super().save(*args, **kwargs)
