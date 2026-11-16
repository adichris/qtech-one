from django.contrib import messages
from django.shortcuts import redirect
from django.shortcuts import render
from dqtech_apps.organisations.access import workspace_required
from django.core.paginator import Paginator
from dqtech_apps.notifications.models import EmailPreference, Notification


@workspace_required
def notifications(request):
    qs=Notification.objects.for_org(request.organisation).filter(user=request.user)
    pref,_=EmailPreference.objects.get_or_create(user=request.user)
    if request.method=='POST':
        if request.POST.get('action')=='email':
            pref.email_alerts=request.POST.get('email_alerts')=='on'
            pref.save(update_fields=['email_alerts','updated_at'])
            messages.success(request,'Email alerts turned on.' if pref.email_alerts else 'Email alerts turned off.')
        else:
            qs.filter(read=False).update(read=True)
        return redirect('notifications')
    return render(request,'workspace/notifications.html',{'title':'Your notifications','pref':pref,
        'notifications':Paginator(qs,30).get_page(request.GET.get('page'))})
