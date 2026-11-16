from django import forms
from dqtech_apps.directory.models import PriceListing
from dqtech_apps.directory.models import PriceSource

class SourceForm(forms.ModelForm):
    class Meta:
        model = PriceSource
        fields = ['name', 'url', 'enabled']

    def clean_url(self):
        from dqtech_apps.directory.ingestion import validated_destination
        value = self.cleaned_data['url']
        try:
            validated_destination(value, resolve=False, organisation=self.instance.organisation)
        except ValueError as error:
            raise forms.ValidationError(str(error))
        return value


class ListingForm(forms.ModelForm):
    def clean_source_url(self):
        value=self.cleaned_data['source_url']
        if value and not value.startswith('https://'):
            raise forms.ValidationError('Use an HTTPS source link.')
        return value

    class Meta:
        model = PriceListing
        fields = ['product', 'category', 'vendor', 'price', 'currency', 'source_url', 'observed_at', 'public']
        widgets = {'observed_at': forms.DateTimeInput(attrs={'type': 'datetime-local'},format='%Y-%m-%dT%H:%M')}
