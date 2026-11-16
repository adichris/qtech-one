from django.conf import settings
from django.db import migrations

OWNERS={
    'organisations':['organisation','membership'], 'accounts':['invitation','loginwindow'],
    'services':['servicerequest','requestcomment','quote'],
    'academy':['course','enrollment','lesson','lessoncompletion','question','quizattempt','certificate'],
    'study':['studygroup','discussionpost'], 'classrooms':['classroomsession','booking'],
    'directory':['pricelisting','priceobservation','pricesource'],
    'integrations':['externalplatform','integrationsettings'], 'files':['attachment'],
    'notifications':['notification'], 'audit':['auditevent'],
}


def transfer(apps,schema_editor,reverse=False):
    alias=schema_editor.connection.alias
    ContentType=apps.get_model('contenttypes','ContentType')
    Permission=apps.get_model('auth','Permission')
    Group=apps.get_model('auth','Group')
    User=apps.get_model(*settings.AUTH_USER_MODEL.split('.'))
    LogEntry=apps.get_model('admin','LogEntry')
    for owner,names in OWNERS.items():
        for name in names:
            old,new=(owner,'workspace') if reverse else ('workspace',owner)
            source=ContentType.objects.using(alias).filter(app_label=old,model=name).first()
            if not source:
                continue
            target=ContentType.objects.using(alias).filter(app_label=new,model=name).first()
            if target and target.pk!=source.pk:
                # Preserve grants if a partially applied deployment already generated
                # destination permissions. Retain the original content-type identity.
                for permission in Permission.objects.using(alias).filter(content_type=target):
                    original=Permission.objects.using(alias).filter(content_type=source,codename=permission.codename).first()
                    if original:
                        for model,field in [(Group.permissions.through,'group_id'),(User.user_permissions.through,'user_id')]:
                            for subject_id in model.objects.using(alias).filter(permission_id=permission.pk).values_list(field,flat=True):
                                model.objects.using(alias).get_or_create(**{field:subject_id,'permission_id':original.pk})
                        permission.delete(using=alias)
                    else:
                        permission.content_type_id=source.pk
                        permission.save(using=alias,update_fields=['content_type'])
                LogEntry.objects.using(alias).filter(content_type_id=target.pk).update(content_type_id=source.pk)
                target.delete(using=alias)
            source.app_label=new
            source.save(using=alias,update_fields=['app_label'])


def forward(apps,schema_editor):
    transfer(apps,schema_editor)


def backward(apps,schema_editor):
    transfer(apps,schema_editor,reverse=True)


class Migration(migrations.Migration):
    dependencies=[('workspace','0005_transfer_app_ownership'),('admin','0003_logentry_add_action_flag_choices')]
    operations=[migrations.RunPython(forward,backward)]
