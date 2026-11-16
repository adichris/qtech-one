from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from dqtech_apps.organisations.access import workspace_required
from dqtech_apps.organisations.access import require_manager
from dqtech_apps.integrations.models import ExternalPlatform
from dqtech_apps.integrations.forms import PlatformForm
from dqtech_apps.core.actions import audit
from urllib.parse import urlsplit,urlunsplit,parse_qsl,urlencode
from django.http import Http404


@workspace_required
def platforms(request):
    return render(request, 'workspace/platforms.html', {'active': 'platforms', 'title': 'One ecosystem. More possibilities.', 'platforms': ExternalPlatform.objects.for_org(request.organisation)})


@workspace_required
def platform_edit(request, pk):
    require_manager(request)
    obj = get_object_or_404(ExternalPlatform.objects.for_org(request.organisation), pk=pk)
    form = PlatformForm(request.POST or None, instance=obj)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            form.save()
            audit(request, 'Updated external platform', obj)
        messages.success(request, 'Platform link updated.')
        return redirect('platforms')
    return render(request, 'workspace/form.html', {'title': 'Configure platform', 'form': form, 'active': 'platforms', 'back': '/platforms/'})


@workspace_required
def open_platform(request,pk):
    platform=get_object_or_404(ExternalPlatform.objects.for_org(request.organisation),pk=pk)
    parsed=urlsplit(platform.url)
    if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password:
        raise Http404('This platform does not have a configured HTTPS destination.')
    query=parse_qsl(parsed.query,keep_blank_values=True)
    if platform.referral_parameter and platform.referral_value:
        query=[(key,value) for key,value in query if key!=platform.referral_parameter]
        query.append((platform.referral_parameter,platform.referral_value))
    return redirect(urlunsplit((parsed.scheme,parsed.netloc,parsed.path,urlencode(query),parsed.fragment)))
