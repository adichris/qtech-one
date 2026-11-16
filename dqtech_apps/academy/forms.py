from django import forms
from dqtech_apps.academy.models import Course
from .models import CourseResource
from dqtech_apps.organisations.models import Membership
from django.contrib.auth import get_user_model
from dqtech_apps.academy.models import Lesson
from dqtech_apps.academy.models import Question

class LessonForm(forms.ModelForm):
    class Meta:
        model = Lesson
        fields = ['title', 'body', 'resource_url', 'position', 'published']
        widgets = {'body': forms.Textarea(attrs={'rows': 10})}

    def clean_resource_url(self):
        value = self.cleaned_data['resource_url']
        if value and not value.startswith('https://'):
            raise forms.ValidationError('Use an HTTPS resource link.')
        return value


class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = ['prompt', 'option_a', 'option_b', 'option_c', 'correct_answer']


class CourseForm(forms.ModelForm):
    def __init__(self,*args,organisation=None,**kwargs):
        super().__init__(*args,**kwargs)
        ids=Membership.objects.filter(organisation=organisation,active=True,role__in=['staff','manager','owner']).values('user_id') if organisation else []
        self.fields['lead_instructor'].queryset=get_user_model().objects.filter(pk__in=ids,is_active=True)

    class Meta:
        model = Course
        fields = ['title', 'category', 'summary', 'instructor', 'lead_instructor', 'duration', 'start_date', 'capacity', 'published', 'public']
        widgets = {'summary': forms.Textarea(attrs={'rows': 3}), 'start_date': forms.DateInput(attrs={'type': 'date'},format='%Y-%m-%d')}


class ResourceForm(forms.ModelForm):
    class Meta:
        model=CourseResource
        fields=['title','url','description','published']
        widgets={'description':forms.Textarea(attrs={'rows':3})}

    def clean_url(self):
        value=self.cleaned_data['url']
        if not value.startswith('https://'):
            raise forms.ValidationError('Use an HTTPS resource URL.')
        return value
