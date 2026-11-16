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
        widgets = {'details': forms.Textarea(attrs={'rows': 6, 'placeholder': 'Goals, audience, pages or features you have in mind, links to examples…'}),
                   'title': forms.TextInput(attrs={'placeholder': 'e.g. New website for our school'})}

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
