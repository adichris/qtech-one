import os
from pathlib import Path
import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def load_env_file(path):
    """Load KEY=VALUE pairs from a local .env file without overriding the real environment.

    Blank values are skipped so they mean "unset". Docker Compose passes .env through env_file,
    and the image excludes .env, so this only affects direct `manage.py` runs.
    """
    if os.getenv('DJANGO_SKIP_DOTENV') == '1' or not path.is_file():
        return
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        key, value = key.strip().removeprefix('export ').strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in '"\'':
            value = value[1:-1]
        if key and value:
            os.environ.setdefault(key, value)


load_env_file(BASE_DIR / '.env')
DEBUG = os.getenv('DJANGO_DEBUG', '0') == '1'
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', '')
if not SECRET_KEY:
    if not DEBUG:
        raise RuntimeError('Set DJANGO_SECRET_KEY, or DJANGO_DEBUG=1 for local development.')
    SECRET_KEY = 'local-development-only-change-before-deployment-09241'
ALLOWED_HOSTS = (os.getenv('DJANGO_ALLOWED_HOSTS') or 'localhost,127.0.0.1,testserver').split(',')
INSTALLED_APPS = ['django.contrib.admin', 'django.contrib.auth', 'django.contrib.contenttypes',
                  'django.contrib.sessions', 'django.contrib.messages', 'django.contrib.staticfiles', 'workspace',
                  'django_otp', 'django_otp.plugins.otp_totp', 'django_otp.plugins.otp_static',
                  'dqtech_apps.organisations',
                  'dqtech_apps.accounts',
                  'dqtech_apps.services',
                  'dqtech_apps.academy',
                  'dqtech_apps.study',
                  'dqtech_apps.classrooms',
                  'dqtech_apps.directory',
                  'dqtech_apps.integrations',
                  'dqtech_apps.files',
                  'dqtech_apps.notifications',
                  'dqtech_apps.audit',
                  'dqtech_apps.website',
]
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware', 'whitenoise.middleware.WhiteNoiseMiddleware',
              'django.contrib.sessions.middleware.SessionMiddleware', 'django.middleware.common.CommonMiddleware',
              'django.middleware.csrf.CsrfViewMiddleware', 'django.contrib.auth.middleware.AuthenticationMiddleware',
              'django_otp.middleware.OTPMiddleware', 'dqtech_apps.accounts.mfa.MFAEnforcement',
              'django.contrib.messages.middleware.MessageMiddleware', 'django.middleware.clickjacking.XFrameOptionsMiddleware',
              'dqtech_apps.accounts.middleware.AuthenticationRateLimit']
ROOT_URLCONF = 'config.urls'
TEMPLATES = [{'BACKEND': 'django.template.backends.django.DjangoTemplates', 'DIRS': [BASE_DIR / 'templates'],
              'APP_DIRS': True, 'OPTIONS': {'context_processors': ['django.template.context_processors.request',
              'django.contrib.auth.context_processors.auth', 'django.contrib.messages.context_processors.messages',
              'workspace.context.navigation']}}]
WSGI_APPLICATION = 'config.wsgi.application'
DATABASES = {'default': dj_database_url.config(default=f'sqlite:///{BASE_DIR / "db.sqlite3"}', conn_max_age=60)}
if os.getenv('DQTECH_RESTORE_DATABASE_URL'):
    DATABASES['restore_check']=dj_database_url.parse(os.environ['DQTECH_RESTORE_DATABASE_URL'],conn_max_age=0)
AUTH_PASSWORD_VALIDATORS = [{'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
                           {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
                           {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
                           {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'}]
LANGUAGE_CODE = 'en-gb'
TIME_ZONE = 'Africa/Accra'
USE_I18N = True
USE_TZ = True
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']
STORAGES = {'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
            'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'}}
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
LOGIN_URL = '/accounts/login/'
LOGIN_REDIRECT_URL = '/workspace/'
LOGOUT_REDIRECT_URL = '/accounts/login/'
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
CSRF_TRUSTED_ORIGINS = list(filter(None, os.getenv('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',')))
EMAIL_BACKEND = os.getenv('DJANGO_EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend' if DEBUG else 'django.core.mail.backends.smtp.EmailBackend')
DEFAULT_FROM_EMAIL = os.getenv('DJANGO_DEFAULT_FROM_EMAIL', 'DQTECH ONE <noreply@localhost>')
EMAIL_HOST = os.getenv('DJANGO_EMAIL_HOST', '')
EMAIL_PORT = int(os.getenv('DJANGO_EMAIL_PORT', '587'))
EMAIL_HOST_USER = os.getenv('DJANGO_EMAIL_USER', '')
EMAIL_HOST_PASSWORD = os.getenv('DJANGO_EMAIL_PASSWORD', '')
EMAIL_USE_TLS = os.getenv('DJANGO_EMAIL_TLS', '1') == '1'
EMAIL_TIMEOUT = 15
PASSWORD_RESET_TIMEOUT = 3600
OTP_TOTP_ISSUER = 'DQTECH ONE'
MEDIA_ROOT = Path(os.getenv('DJANGO_PRIVATE_MEDIA_ROOT') or str(BASE_DIR / 'runtime' / 'private-media'))
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
PRICE_SOURCE_HOSTS = list(filter(None, os.getenv('DQTECH_PRICE_SOURCE_HOSTS', '').lower().split(',')))
INTEGRATION_ENCRYPTION_KEY = os.getenv('DQTECH_INTEGRATION_ENCRYPTION_KEY', '')
if os.getenv('DJANGO_TRUST_PROXY', '0') == '1':
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
LOGGING = {'version': 1, 'disable_existing_loggers': False,
           'handlers': {'console': {'class': 'logging.StreamHandler'}},
           'root': {'handlers': ['console'], 'level': 'INFO'}}
DQTECH_SITE_URL = os.getenv('DQTECH_SITE_URL') or 'http://127.0.0.1:8000'
DQTECH_SITE_ORGANISATION = os.getenv('DQTECH_SITE_ORGANISATION', '')
DQTECH_WIFI_COVERAGE = os.getenv('DQTECH_WIFI_COVERAGE') or 'UENR Hall 2 and environs, Sunyani'
DQTECH_WIFI_WHATSAPP_URL = os.getenv('DQTECH_WIFI_WHATSAPP_URL', '')
# Centipid Billing (WiFi subscribers) — a view-only API key, server-side only.
CENTIPID_BASE_URL = os.getenv('CENTIPID_BASE_URL', '')
CENTIPID_API_KEY = os.getenv('CENTIPID_API_KEY', '')
CENTIPID_TIMEOUT = int(os.getenv('CENTIPID_TIMEOUT', '10'))
CENTIPID_HEADER_STYLE = os.getenv('CENTIPID_HEADER_STYLE', 'curl')  # curl | json | ajax — see centipid_probe --paths
# Centipid's own subscriber portal (works only while connected to the WiFi). Defaults to CENTIPID_BASE_URL.
DQTECH_WIFI_PORTAL_URL = os.getenv('DQTECH_WIFI_PORTAL_URL', '')
# Let WiFi customers sign in with their captive-portal username + password (checked against Centipid).
WIFI_PASSWORD_LOGIN = os.getenv('WIFI_PASSWORD_LOGIN', '1') == '1'
# Arkesel SMS — sign-in codes for the WiFi customer page.
ARKESEL_API_KEY = os.getenv('ARKESEL_API_KEY', '')
ARKESEL_SENDER_ID = os.getenv('ARKESEL_SENDER_ID', 'DQ WiFi')
DQTECH_EMAIL_ALERTS = os.getenv('DQTECH_EMAIL_ALERTS', '1') == '1'
DQTECH_CONTACT_EMAIL = os.getenv('DQTECH_CONTACT_EMAIL', 'adichriz@gmail.com')
