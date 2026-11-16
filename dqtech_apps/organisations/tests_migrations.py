from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class AppOwnershipMigrationTests(TransactionTestCase):
    def test_legacy_rows_and_permission_grants_survive_app_transfer(self):
        executor=MigrationExecutor(connection)
        leaves=executor.loader.graph.leaf_nodes()
        try:
            executor.migrate([('workspace','0004_integrationsettings')])
            old=executor.loader.project_state([('workspace','0004_integrationsettings'),
                ('contenttypes','0002_remove_content_type_name'),('auth','0012_alter_user_first_name_max_length')]).apps
            Organisation=old.get_model('workspace','Organisation')
            Course=old.get_model('workspace','Course')
            ContentType=old.get_model('contenttypes','ContentType')
            Permission=old.get_model('auth','Permission')
            Group=old.get_model('auth','Group')
            org=Organisation.objects.create(name='Migration organisation',slug='migration-org')
            course=Course.objects.create(organisation=org,title='Preserved course',category='AI',summary='Preserved material',
                instructor='Team',duration='Week',start_date='2026-11-08',capacity=12)
            ct,_=ContentType.objects.get_or_create(app_label='workspace',model='course')
            permission,_=Permission.objects.get_or_create(content_type=ct,codename='change_course',defaults={'name':'Can change course'})
            group=Group.objects.create(name='Migration instructors')
            group.permissions.add(permission)
            course_id,ct_id,permission_id=course.pk,ct.pk,permission.pk
            executor=MigrationExecutor(connection)
            executor.migrate(leaves)
            current=executor.loader.project_state(leaves).apps
            self.assertEqual(current.get_model('academy','Course').objects.get(pk=course_id).summary,'Preserved material')
            newct=current.get_model('contenttypes','ContentType').objects.get(app_label='academy',model='course')
            self.assertEqual(newct.pk,ct_id)
            self.assertTrue(current.get_model('auth','Group').objects.get(pk=group.pk).permissions.filter(pk=permission_id).exists())
        finally:
            MigrationExecutor(connection).migrate(leaves)
