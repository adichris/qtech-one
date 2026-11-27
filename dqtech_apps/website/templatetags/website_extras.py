from django import template

from ..centipid import human_bytes

register = template.Library()


@register.filter(name='bytes')
def bytes_filter(value):
    try:
        return human_bytes(float(value)) if value not in (None, '') else '—'
    except (TypeError, ValueError):
        return '—'
