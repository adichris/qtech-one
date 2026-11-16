from django import forms
from dqtech_apps.services.models import ServiceRequest
from dqtech_apps.services.models import Quote
from .models import ServiceBrief, Milestone, Deliverable
from dqtech_apps.organisations.models import Membership
from django.contrib.auth import get_user_model

class QuoteForm(forms.ModelForm):
    class Meta:
        model = Quote
        fields = ['description', 'amount', 'currency', 'valid_until']
        widgets = {'description': forms.Textarea(attrs={'rows': 4}), 'valid_until': forms.DateInput(attrs={'type': 'date'},format='%Y-%m-%d')}

    def clean_valid_until(self):
        from django.utils import timezone
        value = self.cleaned_data['valid_until']
        if value < timezone.localdate():
            raise forms.ValidationError('The expiry date cannot be in the past.')
        return value


class RequestForm(forms.ModelForm):
    class Meta:
        model = ServiceRequest
        fields = ['title', 'service', 'description', 'location', 'requested_date']
        widgets = {'description': forms.Textarea(attrs={'rows': 5}), 'requested_date': forms.DateInput(attrs={'type': 'date'},format='%Y-%m-%d')}


class BriefForm(forms.ModelForm):
    class Meta:
        model=ServiceBrief
        fields=['work_type','objectives','delivery_format','equipment_reference','site_or_dataset','operational_notes']
        widgets={'objectives':forms.Textarea(attrs={'rows':4}),'operational_notes':forms.Textarea(attrs={'rows':4})}

    def __init__(self,*args,service,**kwargs):
        super().__init__(*args,**kwargs)
        choices={'drone':['survey','drone_training','maintenance'],'research':['data_analysis','research_writing'],
                 'institution':['digital_support'],'telegenic':['camera_training']}
        self.fields['work_type'].choices=[(value,label) for value,label in ServiceBrief._meta.get_field('work_type').choices if value in choices[service]]


class MilestoneForm(forms.ModelForm):
    class Meta:
        model=Milestone
        fields=['title','description','due_at','assigned_to']
        widgets={'description':forms.Textarea(attrs={'rows':3}),'due_at':forms.DateTimeInput(attrs={'type':'datetime-local'},format='%Y-%m-%dT%H:%M')}

    def __init__(self,*args,organisation,**kwargs):
        super().__init__(*args,**kwargs)
        ids=Membership.objects.filter(organisation=organisation,active=True,role__in=['staff','manager','owner']).values('user_id')
        self.fields['assigned_to'].queryset=get_user_model().objects.filter(pk__in=ids,is_active=True)


class DeliverableForm(forms.ModelForm):
    class Meta:
        model=Deliverable
        fields=['title','attachment','notes','supersedes']
        widgets={'notes':forms.Textarea(attrs={'rows':4})}

    def __init__(self,*args,service_request,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['attachment'].queryset=service_request.attachments.filter(deliverable__isnull=True)
        self.fields['attachment'].label_from_instance=lambda obj:obj.original_name
        self.fields['supersedes'].queryset=service_request.deliverables.filter(status='changes',replacement__isnull=True)
        self.fields['supersedes'].label='Previous version being replaced (optional)'
        self.fields['supersedes'].label_from_instance=lambda obj:obj.title


class DeliverableReviewForm(forms.Form):
    decision=forms.ChoiceField(choices=[('accepted','Accept deliverable'),('changes','Request changes')])
    review_notes=forms.CharField(max_length=5000,required=False,widget=forms.Textarea(attrs={'rows':4}))

    def clean(self):
        data=super().clean()
        if data.get('decision')=='changes' and not data.get('review_notes','').strip():
            self.add_error('review_notes','Describe the changes you need.')
        return data
