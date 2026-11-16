from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST
from dqtech_apps.organisations.access import workspace_required
from dqtech_apps.organisations.access import require_manager
from dqtech_apps.study.models import StudyGroup
from django.core.paginator import Paginator
from dqtech_apps.study.models import DiscussionPost
from dqtech_apps.core.forms import TextForm
from dqtech_apps.files.forms import UploadForm
from dqtech_apps.core.actions import audit
from dqtech_apps.core.actions import manager


@workspace_required
def study(request):
    return render(request, 'workspace/study.html', {'active': 'study', 'title': 'Go further, together.',
        'groups': StudyGroup.objects.for_org(request.organisation).filter(archived=False).prefetch_related('members'),
        'joined': set(StudyGroup.objects.for_org(request.organisation).filter(members=request.user).values_list('pk', flat=True))})


@workspace_required
@require_POST
def join_group(request, pk):
    with transaction.atomic():
        obj = get_object_or_404(StudyGroup.objects.for_org(request.organisation).select_for_update(), pk=pk, archived=False)
        if obj.members.filter(pk=request.user.pk).exists():
            obj.members.remove(request.user)
            audit(request, 'Left study group', obj)
        else:
            obj.members.add(request.user)
            audit(request, 'Joined study group', obj)
    return redirect('study')


def group_for(request, pk):
    obj=get_object_or_404(StudyGroup.objects.for_org(request.organisation),pk=pk,archived=False)
    if not manager(request) and not obj.members.filter(pk=request.user.pk).exists():
        raise PermissionDenied('Join this study group to read and share discussions.')
    return obj


@workspace_required
def group_detail(request, pk):
    group=group_for(request,pk)
    form=TextForm(request.POST or None)
    if request.method=='POST' and form.is_valid():
        with transaction.atomic():
            post=DiscussionPost.objects.create(organisation=request.organisation,group=group,author=request.user,body=form.cleaned_data['body'])
            audit(request,'Posted to study discussion',post)
        return redirect('group_detail',pk=pk)
    posts=Paginator(group.posts.filter(hidden=False).select_related('author'),20).get_page(request.GET.get('page'))
    return render(request,'workspace/group_detail.html',{'title':group.title,'active':'study','group':group,'posts':posts,'form':form,'upload_form':UploadForm()})


@workspace_required
@require_POST
def moderate_post(request, pk):
    require_manager(request)
    obj=get_object_or_404(DiscussionPost.objects.for_org(request.organisation),pk=pk)
    obj.hidden=True
    with transaction.atomic():
        obj.save(update_fields=['hidden','updated_at'])
        audit(request,'Moderated discussion post',obj)
    return redirect('group_detail',pk=obj.group_id)
