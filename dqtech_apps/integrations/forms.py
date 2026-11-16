from django import forms
from dqtech_apps.integrations.models import ExternalPlatform

class PlatformForm(forms.ModelForm):
    class Meta:
        model = ExternalPlatform
        fields = ['name', 'description', 'url']
        widgets = {'description': forms.Textarea(attrs={'rows': 3})}

    def clean_url(self):
        value = self.cleaned_data['url']
        if value and not value.startswith('https://'):
            raise forms.ValidationError('Use an HTTPS platform URL.')
        return value
