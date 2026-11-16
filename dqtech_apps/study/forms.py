from django import forms
from dqtech_apps.study.models import StudyGroup

class StudyForm(forms.ModelForm):
    class Meta:
        model = StudyGroup
        fields = ['title', 'topic', 'description', 'meeting_note', 'public']
        widgets = {'description': forms.Textarea(attrs={'rows': 3})}
