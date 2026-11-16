from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.views.decorators.http import require_POST
from dqtech_apps.organisations.access import workspace_required
from pathlib import Path
from django.http import FileResponse
from django.http import Http404
from django.urls import reverse
from dqtech_apps.files.models import Attachment
from dqtech_apps.files.forms import UploadForm
from dqtech_apps.core.actions import audit
from dqtech_apps.core.actions import visible_requests
from dqtech_apps.study.views import group_for


@workspace_required
@require_POST
def upload(request, kind, pk):
    if kind=='request':
        parent=get_object_or_404(visible_requests(request),pk=pk)
        target=reverse('request_detail',args=[pk])
    elif kind=='group':
        parent=group_for(request,pk)
        target=reverse('group_detail',args=[pk])
    elif kind=='course':
        from dqtech_apps.academy.views import course_for
        from dqtech_apps.academy.permissions import require_teacher
        parent=course_for(request,pk)
        require_teacher(request,parent)
        target=reverse('course_detail',args=[pk])
    else:
        raise Http404
    form=UploadForm(request.POST,request.FILES)
    if form.is_valid():
        file=form.cleaned_data['file']
        attachment=Attachment(organisation=request.organisation,uploaded_by=request.user,original_name=Path(file.name).name[:200],size=file.size,**{kind:parent})
        # File storage is outside the database transaction; clean up if the DB write fails.
        try:
            with transaction.atomic():
                attachment.file=file
                attachment.save()
                audit(request,'Uploaded private attachment',attachment)
        except Exception:
            if attachment.file and attachment.file._committed:
                attachment.file.delete(save=False)
            raise
        messages.success(request,'File uploaded. Downloads are restricted to this workspace conversation.')
    else:
        messages.error(request,' '.join(str(e) for errors in form.errors.values() for e in errors))
    return redirect(target)


@workspace_required
def download(request, pk):
    obj=get_object_or_404(Attachment.objects.for_org(request.organisation),pk=pk)
    if obj.request_id:
        get_object_or_404(visible_requests(request),pk=obj.request_id)
    elif obj.group_id:
        group_for(request,obj.group_id)
    else:
        from dqtech_apps.academy.views import course_for,require_enrolled
        course=course_for(request,obj.course_id)
        require_enrolled(request,course)
    try:
        response=FileResponse(obj.file.open('rb'),as_attachment=True,filename=obj.original_name,content_type='application/octet-stream')
    except FileNotFoundError:
        raise Http404('The file is no longer available.')
    response['X-Content-Type-Options']='nosniff'
    response['Cache-Control']='private, no-store'
    return response
