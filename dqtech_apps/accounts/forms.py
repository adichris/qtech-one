from django import forms
from dqtech_apps.accounts.models import Invitation
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

class InviteForm(forms.ModelForm):
    class Meta:
        model = Invitation
        fields = ['email', 'role']


class AcceptInviteForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ['username', 'first_name', 'last_name']


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name']
