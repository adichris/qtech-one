from django import forms
from django.utils.text import slugify
from .models import Organisation


class WorkspaceSetupForm(forms.Form):
    action = forms.ChoiceField(choices=[('create', 'Create a new organisation'), ('join', 'Join an existing organisation as owner')],
                               widget=forms.RadioSelect(attrs={'x-model': 'action'}), initial='create')
    name = forms.CharField(label='Organisation name', max_length=160, required=False, initial='Digital Quotient Technologies')
    slug = forms.SlugField(label='Short ID (letters, numbers, dashes)', max_length=50, required=False, initial='dqtech')
    organisation = forms.ModelChoiceField(label='Organisation', queryset=Organisation.objects.order_by('name'), required=False)
    password = forms.CharField(label='Confirm your password', widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'}))

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        if Organisation.objects.exists():
            self.fields['action'].initial = 'join'
            self.fields['organisation'].initial = Organisation.objects.order_by('id').first()

    def clean_password(self):
        if not self.user.check_password(self.cleaned_data['password']):
            raise forms.ValidationError('That password is not correct.')
        return ''

    def clean(self):
        data = super().clean()
        if data.get('action') == 'join':
            if not data.get('organisation'):
                self.add_error('organisation', 'Choose an organisation.')
        else:
            if not (data.get('name') or '').strip():
                self.add_error('name', 'Enter the organisation name.')
            slug = data.get('slug') or slugify(data.get('name') or '')
            if not slug:
                self.add_error('slug', 'Enter a short ID.')
            elif Organisation.objects.filter(slug=slug).exists():
                self.add_error('slug', 'That ID is already used. Choose "Join an existing organisation" instead.')
            data['slug'] = slug
        return data
