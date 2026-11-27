from .access import membership_for

APPS = [
    ('overview', 'Overview', '/workspace/', 'fa-gauge-high'),
    ('requests', 'Service desk', '/requests/', 'fa-briefcase'),
    ('academy', 'Academy', '/academy/', 'fa-graduation-cap'),
    ('study', 'Study Alliance', '/study/', 'fa-users'),
    ('classroom', 'Proxy Classroom', '/classroom/', 'fa-chalkboard-user'),
    ('directory', 'Price directory', '/directory/', 'fa-tags'),
    ('platforms', 'Connected platforms', '/platforms/', 'fa-arrow-up-right-from-square'),
    ('enquiries', 'Website enquiries', '/enquiries/', 'fa-envelope-open-text'),
    ('team', 'People & access', '/team/', 'fa-user-shield'),
    ('settings', 'Settings & connections', '/settings/connections/', 'fa-gear'),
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
