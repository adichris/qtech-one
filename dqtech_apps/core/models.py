import uuid
from django.db import models


class ScopedQuerySet(models.QuerySet):
    def for_org(self, organisation):
        if not organisation:
            return self.none()
        return self.filter(organisation=organisation)


class TenantRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organisation = models.ForeignKey("organisations.Organisation", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    objects = ScopedQuerySet.as_manager()

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        for field in self._meta.fields:
            if field.is_relation and field.name != 'organisation' and getattr(self, field.attname, None):
                related = getattr(self, field.name)
                if isinstance(related, TenantRecord) and related.organisation_id != self.organisation_id:
                    raise ValidationError({field.name: 'Related records must belong to the same organisation.'})

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)

    class Meta:
        abstract = True
