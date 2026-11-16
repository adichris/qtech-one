from django.core.exceptions import PermissionDenied


def can_teach(request,course):
    return request.membership.role in ('owner','manager') or (
        request.membership.role=='staff' and course.lead_instructor_id==request.user.pk)


def require_teacher(request,course):
    if not can_teach(request,course):
        raise PermissionDenied('You must be an organisation manager or the assigned course instructor.')
