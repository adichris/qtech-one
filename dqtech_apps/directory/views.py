from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST
from dqtech_apps.organisations.access import workspace_required
from dqtech_apps.organisations.access import require_manager
from dqtech_apps.directory.models import PriceListing
from dqtech_apps.directory.models import PriceSource
from dqtech_apps.directory.forms import SourceForm
from dqtech_apps.core.actions import audit


@workspace_required
def directory(request):
    qs = PriceListing.objects.for_org(request.organisation).filter(archived=False)
    if request.GET.get('q'):
        qs = qs.filter(Q(product__icontains=request.GET['q']) | Q(vendor__icontains=request.GET['q']))
    return render(request, 'workspace/directory.html', {'active': 'directory', 'title': 'Better information. Better decisions.', 'listings': qs[:100]})


@workspace_required
def price_history(request, pk):
    obj=get_object_or_404(PriceListing.objects.for_org(request.organisation),pk=pk,archived=False)
    return render(request,'workspace/price_history.html',{'title':obj.product,'active':'directory','listing':obj,'observations':obj.observations.all()[:100]})


@workspace_required
def price_sources(request):
    require_manager(request)
    form=SourceForm(request.POST or None,instance=PriceSource(organisation=request.organisation))
    if request.method=='POST' and form.is_valid():
        if PriceSource.objects.for_org(request.organisation).filter(url=form.cleaned_data['url']).exists():
            form.add_error('url','This source is already configured.')
        else:
            with transaction.atomic():
                source=form.save()
                audit(request,'Added price source',source)
            return redirect('price_sources')
    return render(request,'workspace/sources.html',{'title':'Price data sources','active':'directory','form':form,'sources':PriceSource.objects.for_org(request.organisation)})


@workspace_required
@require_POST
def source_toggle(request, pk):
    require_manager(request)
    with transaction.atomic():
        source=get_object_or_404(PriceSource.objects.for_org(request.organisation).select_for_update(),pk=pk)
        source.enabled=not source.enabled
        source.save(update_fields=['enabled','updated_at'])
        audit(request,'Changed price source state',source)
    return redirect('price_sources')
