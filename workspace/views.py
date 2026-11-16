"""Compatibility view exports. URL routing uses the dedicated apps."""
from dqtech_apps.core.actions import audit, visible_requests, notify, manager, form_page
from dqtech_apps.services.views import requests_list, request_create, request_detail, request_comment, quote_create, quote_decide, assign_request, export_requests
from dqtech_apps.academy.views import academy, enroll, course_for, require_enrolled, update_progress, course_detail, lesson_detail, course_content, quiz, certificate
from dqtech_apps.study.views import study, join_group, group_for, group_detail, moderate_post
from dqtech_apps.classrooms.views import classroom, book, attendance
from dqtech_apps.directory.views import directory, price_history, price_sources, source_toggle
from dqtech_apps.integrations.views import platforms, platform_edit
from dqtech_apps.accounts.views import profile, invite, accept_invite, revoke_invite
from dqtech_apps.organisations.views import team, member_role, switch_org, member_active
from dqtech_apps.files.views import upload, download
from dqtech_apps.notifications.views import notifications
from dqtech_apps.audit.views import activity
from workspace.shell import overview, search, content_create, content_edit, archive_content
