"""Compatibility exports. Model ownership lives in the dedicated Django apps."""
from dqtech_apps.core.models import TenantRecord, ScopedQuerySet
from dqtech_apps.files.models import private_upload
from dqtech_apps.organisations.models import Organisation, Membership
from dqtech_apps.accounts.models import Invitation, LoginWindow
from dqtech_apps.services.models import ServiceRequest, RequestComment, Quote
from dqtech_apps.academy.models import Course, Enrollment, Lesson, LessonCompletion, Question, QuizAttempt, Certificate
from dqtech_apps.study.models import StudyGroup, DiscussionPost
from dqtech_apps.classrooms.models import ClassroomSession, Booking
from dqtech_apps.directory.models import PriceListing, PriceObservation, PriceSource
from dqtech_apps.integrations.models import ExternalPlatform, IntegrationSettings
from dqtech_apps.files.models import Attachment
from dqtech_apps.notifications.models import Notification
from dqtech_apps.audit.models import AuditEvent
