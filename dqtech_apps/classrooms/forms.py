from django import forms
from dqtech_apps.classrooms.models import ClassroomSession

class SessionForm(forms.ModelForm):
    class Meta:
        model = ClassroomSession
        fields = ['title', 'venue', 'starts_at', 'ends_at', 'capacity', 'host', 'public']
        widgets = {key: forms.DateTimeInput(attrs={'type': 'datetime-local'},format='%Y-%m-%dT%H:%M') for key in ['starts_at', 'ends_at']}

    def clean(self):
        data = super().clean()
        if data.get('starts_at') and data.get('ends_at') and data['ends_at'] <= data['starts_at']:
            raise forms.ValidationError('End time must be after start time.')
        return data
