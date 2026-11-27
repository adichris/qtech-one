import secrets
from django.conf import settings
from django.db import models
from django.urls import reverse
from dqtech_apps.core.models import TenantRecord


class Programme(models.Model):
    """A public programme or service line shown on the website."""
    class Category(models.TextChoices):
        DIGITAL = 'digital', 'Digital & web'
        TRAINING = 'training', 'Training & academy'
        SERVICES = 'services', 'Professional services'
        COMMUNITY = 'community', 'Community programmes'

    title = models.CharField(max_length=160)
    slug = models.SlugField(unique=True)
    category = models.CharField(max_length=16, choices=Category.choices)
    icon = models.CharField(max_length=40, default='fa-graduation-cap', help_text='Font Awesome 6 Free solid icon class, e.g. fa-globe.')
    tagline = models.CharField(max_length=200)
    summary = models.TextField()
    outcomes = models.TextField(blank=True, help_text='One outcome per line.')
    audience = models.CharField(max_length=200, blank=True)
    duration = models.CharField(max_length=80, blank=True)
    delivery_format = models.CharField(max_length=120, blank=True)
    request_kind = models.CharField(max_length=20, blank=True, help_text='Pre-selects this work type on the request form.')
    featured = models.BooleanField(default=False)
    published = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=100)

    class Meta:
        ordering = ['order', 'title']

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('site_programme', args=[self.slug])

    def outcome_list(self):
        return [line.strip() for line in self.outcomes.splitlines() if line.strip()]


class StaffProfile(models.Model):
    """A public staff profile. Only published profiles are visible."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='staff_profile')
    name = models.CharField(max_length=160)
    slug = models.SlugField(unique=True)
    role_title = models.CharField(max_length=160)
    headline = models.CharField(max_length=220, blank=True)
    bio = models.TextField()
    expertise = models.CharField(max_length=400, blank=True, help_text='Comma-separated skills.')
    location = models.CharField(max_length=120, blank=True)
    email = models.EmailField(blank=True)
    show_email = models.BooleanField(default=False, help_text='Show the email address publicly.')
    phone = models.CharField(max_length=40, blank=True)
    show_phone = models.BooleanField(default=False)
    linkedin = models.URLField(blank=True)
    github = models.URLField(blank=True)
    website = models.URLField(blank=True)
    programmes = models.ManyToManyField(Programme, blank=True, related_name='staff')
    accepts_requests = models.BooleanField(default=True, help_text='Show a "work with" button on the profile.')
    published = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=100)

    class Meta:
        ordering = ['order', 'name']

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('site_person', args=[self.slug])

    def initials(self):
        return ''.join(part[0] for part in self.name.split()[:2]).upper()

    def skills(self):
        return [s.strip() for s in self.expertise.split(',') if s.strip()]


def new_reference():
    return 'DQ-' + secrets.token_hex(3).upper()


class WorkRequest(TenantRecord):
    """A public enquiry submitted from the website, reviewed in the workspace."""
    class Kind(models.TextChoices):
        SOLUTION = 'solution', 'Any digital solution'
        JOB = 'job', 'Job or contract work'
        WEBSITE = 'website', 'Website design & development'
        WEB_APP = 'web_app', 'Software, web or mobile app'
        IT_SUPPORT = 'it_support', 'IT support & networking'
        WIFI = 'wifi', 'Internet & WiFi'
        BRANDING = 'branding', 'Branding & digital content'
        DRONE = 'drone', 'Drone services'
        RESEARCH = 'research', 'Research support'
        INSTITUTION = 'institution', 'Institutional digital support'
        TRAINING = 'training', 'Training or programme enrolment'
        OTHER = 'other', 'Something else'

    class Budget(models.TextChoices):
        UNSURE = 'unsure', 'Not sure yet'
        SMALL = 'small', 'Under GHS 5,000'
        MEDIUM = 'medium', 'GHS 5,000 – 20,000'
        LARGE = 'large', 'GHS 20,000 – 50,000'
        XL = 'xl', 'Above GHS 50,000'

    class Timeline(models.TextChoices):
        FLEXIBLE = 'flexible', 'Flexible'
        ASAP = 'asap', 'As soon as possible'
        MONTH = 'month', 'Within a month'
        QUARTER = 'quarter', 'Within three months'

    class Status(models.TextChoices):
        NEW = 'new', 'New'
        CONTACTED = 'contacted', 'Contacted'
        CONVERTED = 'converted', 'Converted to service request'
        CLOSED = 'closed', 'Closed'

    # Maps public work types onto the service desk's service lines.
    SERVICE_MAP = {'solution': 'web', 'job': 'web', 'website': 'web', 'web_app': 'web', 'branding': 'web',
                   'it_support': 'institution', 'wifi': 'institution', 'drone': 'drone', 'research': 'research',
                   'institution': 'institution', 'training': 'telegenic', 'other': 'institution'}

    reference = models.CharField(max_length=12, unique=True, default=new_reference, editable=False)
    kind = models.CharField('What do you need?', max_length=20, choices=Kind.choices, default=Kind.SOLUTION)
    name = models.CharField('Your name', max_length=160)
    email = models.EmailField('Email address', blank=True)
    phone = models.CharField('Phone (optional)', max_length=40, blank=True)
    company = models.CharField('Organisation (optional)', max_length=160, blank=True)
    title = models.CharField('Short title', max_length=180)
    details = models.TextField('Describe the work or problem')
    budget = models.CharField(max_length=10, choices=Budget.choices, default=Budget.UNSURE)
    timeline = models.CharField(max_length=10, choices=Timeline.choices, default=Timeline.FLEXIBLE)
    programme = models.ForeignKey(Programme, null=True, blank=True, on_delete=models.SET_NULL, related_name='requests')
    preferred_staff = models.ForeignKey(StaffProfile, null=True, blank=True, on_delete=models.SET_NULL, related_name='requests')
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.NEW)
    internal_notes = models.TextField(blank=True)
    service_request = models.ForeignKey('services.ServiceRequest', null=True, blank=True, on_delete=models.SET_NULL, related_name='website_enquiries')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.reference} · {self.title}'


class WifiPlan(models.Model):
    """A data bundle on the Digital Quotient WiFi network. Shown on /wifi/."""
    name = models.CharField(max_length=40, help_text='e.g. 1 GB')
    data_gb = models.DecimalField('Data (GB)', max_digits=6, decimal_places=1)
    validity_days = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=8, decimal_places=2)
    currency = models.CharField(max_length=3, default='GHS')
    popular = models.BooleanField(default=False, help_text='Highlight as the most popular plan.')
    active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=100)

    class Meta:
        ordering = ['order', 'price']
        verbose_name = 'WiFi plan'

    def __str__(self):
        return f'{self.name} · {self.validity_days} day{"s" if self.validity_days != 1 else ""} · {self.currency} {self.price.normalize():f}'

    def price_display(self):
        symbol = 'GH₵' if self.currency == 'GHS' else f'{self.currency} '
        return f'{symbol}{self.price.normalize():f}'


class WifiContact(models.Model):
    """A public WiFi help-line contact."""
    name = models.CharField(max_length=80)
    phone = models.CharField(max_length=30, help_text='Local format, e.g. 0599 784 780')
    whatsapp = models.BooleanField('Reachable on WhatsApp', default=True)
    active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=100)

    class Meta:
        ordering = ['order', 'name']
        verbose_name = 'WiFi help contact'

    def __str__(self):
        return f'{self.name} · {self.phone}'

    def digits(self):
        return ''.join(ch for ch in self.phone if ch.isdigit())

    def international(self):
        """Ghana numbers: 0599784780 -> 233599784780 for tel: and wa.me links."""
        d = self.digits()
        return '233' + d[1:] if d.startswith('0') and len(d) == 10 else d
