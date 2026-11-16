from .access import membership_for

APPS = [
    ('overview', 'Overview', '/', '◈'),
    ('requests', 'Service desk', '/requests/', '▤'),
    ('academy', 'Academy', '/academy/', '◇'),
    ('study', 'Study Alliance', '/study/', '◎'),
    ('classroom', 'Proxy Classroom', '/classroom/', '▣'),
    ('directory', 'Price directory', '/directory/', '▥'),
    ('platforms', 'Connected platforms', '/platforms/', '↗'),
    ('enquiries', 'Website enquiries', '/enquiries/', '✉'),
    ('team', 'People & access', '/team/', '♧'),
    ('settings', 'Settings & connections', '/settings/connections/', '⚙'),
]


def navigation(request):
    if not request.user.is_authenticated:
        return {'apps': APPS}
    membership = getattr(request, 'membership', None) or membership_for(request)
    from .models import Notification
    return {'apps': APPS, 'membership': membership,
            'unread_count': Notification.objects.for_org(membership.organisation).filter(user=request.user, read=False).count() if membership else 0,
            'organisation': membership.organisation if membership else None,
            'can_operate': membership and membership.role in ('owner', 'manager', 'staff'),
            'can_manage': membership and membership.role in ('owner', 'manager'),
            'memberships': request.user.membership_set.filter(active=True).select_related('organisation')}
