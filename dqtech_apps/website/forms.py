from django import forms
from .models import WorkRequest


class WorkRequestForm(forms.ModelForm):
    # Honeypot: hidden from people, often filled by bots.
    fax_number = forms.CharField(required=False, label='Leave this empty',
                                 widget=forms.TextInput(attrs={'tabindex': '-1', 'autocomplete': 'off'}))
    consent = forms.BooleanField(label='I agree that DQTECH may contact me about this request.')

    class Meta:
        model = WorkRequest
        fields = ['kind', 'title', 'details', 'budget', 'timeline', 'name', 'email', 'phone', 'company']
        widgets = {'details': forms.Textarea(attrs={'rows': 6, 'placeholder': 'What needs doing, who it is for, any deadline, and links or examples that help…'}),
                   'title': forms.TextInput(attrs={'placeholder': 'e.g. Inventory system for our shop, laptop repair, office network setup'})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].required = True  # the general form replies by email

    def clean_fax_number(self):
        if self.cleaned_data.get('fax_number'):
            raise forms.ValidationError('Unable to submit this form.')
        return ''

    def clean_details(self):
        details = self.cleaned_data['details'].strip()
        if len(details) < 20:
            raise forms.ValidationError('Please add a little more detail (at least 20 characters).')
        return details[:5000]


class EnquiryUpdateForm(forms.ModelForm):
    class Meta:
        model = WorkRequest
        fields = ['status', 'internal_notes']
        widgets = {'internal_notes': forms.Textarea(attrs={'rows': 4})}


class WifiEnquiryForm(forms.Form):
    TOPICS = [('subscribe', 'Subscribe to a data plan'), ('coverage', 'Bring WiFi to my hostel or area'),
              ('support', 'Connection or payment problem'), ('business', 'WiFi for a business or institution'),
              ('question', 'General question')]
    topic = forms.ChoiceField(label='How can we help?', choices=TOPICS)
    plan = forms.ModelChoiceField(label='Plan (optional)', queryset=None, required=False, empty_label='No specific plan')
    name = forms.CharField(label='Your name', max_length=160)
    phone = forms.CharField(label='Phone / MoMo number', max_length=40,
                            widget=forms.TextInput(attrs={'inputmode': 'tel', 'autocomplete': 'tel', 'placeholder': 'e.g. 024 000 0000'}))
    email = forms.EmailField(label='Email (optional)', required=False)
    location = forms.CharField(label='Hall, hostel or area', max_length=160, required=False,
                               widget=forms.TextInput(attrs={'placeholder': 'e.g. UENR Hall 2, room 214'}))
    message = forms.CharField(label='Message (optional)', required=False, max_length=3000,
                              widget=forms.Textarea(attrs={'rows': 4, 'placeholder': 'Tell us anything that helps — e.g. what happened, or how many people need access.'}))
    fax_number = forms.CharField(required=False, label='Leave this empty',
                                 widget=forms.TextInput(attrs={'tabindex': '-1', 'autocomplete': 'off'}))
    consent = forms.BooleanField(label='I agree that DQTECH may call, text or WhatsApp me about this.')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from .models import WifiPlan
        self.fields['plan'].queryset = WifiPlan.objects.filter(active=True)

    def clean_fax_number(self):
        if self.cleaned_data.get('fax_number'):
            raise forms.ValidationError('Unable to submit this form.')
        return ''

    def clean_phone(self):
        phone = self.cleaned_data['phone'].strip()
        digits = ''.join(ch for ch in phone if ch.isdigit())
        if not 9 <= len(digits) <= 15:
            raise forms.ValidationError('Enter a valid phone number.')
        return phone

    def clean(self):
        data = super().clean()
        if data.get('topic') in ('support', 'question', 'business') and not (data.get('message') or '').strip():
            self.add_error('message', 'Please describe what you need.')
        return data
