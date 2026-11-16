"""Compatibility form imports; implementations are domain-owned."""
from dqtech_apps.core.forms import TextForm
from dqtech_apps.files.forms import UploadForm
from dqtech_apps.academy.forms import LessonForm, QuestionForm, CourseForm
from dqtech_apps.services.forms import QuoteForm, RequestForm
from dqtech_apps.accounts.forms import InviteForm, AcceptInviteForm, ProfileForm
from dqtech_apps.directory.forms import SourceForm, ListingForm
from dqtech_apps.study.forms import StudyForm
from dqtech_apps.classrooms.forms import SessionForm
from dqtech_apps.integrations.forms import PlatformForm
