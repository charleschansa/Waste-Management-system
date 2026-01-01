from pathlib import Path
import os


def env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {'1', 'true', 'yes', 'on'}

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Quick-start development settings - unsuitable for production
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'dev-secret-key')
DEBUG = True
ALLOWED_HOSTS = []

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'crispy_forms',
    'crispy_bootstrap5',
    'accounts',
    'waste',
    'dashboard',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'waste_management_system.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'waste.context_processors.notifications',
            ],
        },
    },
]

WSGI_APPLICATION = 'waste_management_system.wsgi.application'

# Database
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

AUTH_USER_MODEL = 'accounts.User'

LOGIN_REDIRECT_URL = 'dashboard:home'
LOGOUT_REDIRECT_URL = 'accounts:login'

# django-crispy-forms configuration
CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"
CRISPY_TEMPLATE_PACK = 'bootstrap5'

_default_email_backend = 'django.core.mail.backends.console.EmailBackend' if DEBUG else 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_BACKEND = os.environ.get('DJANGO_EMAIL_BACKEND', _default_email_backend)

MAILGUN_SMTP_LOGIN = os.environ.get('MAILGUN_SMTP_LOGIN')
MAILGUN_SMTP_SERVER = os.environ.get('MAILGUN_SMTP_SERVER', 'smtp.mailgun.org')
MAILGUN_SMTP_PORT = int(os.environ.get('MAILGUN_SMTP_PORT', 587))
MAILGUN_FROM_EMAIL = os.environ.get('MAILGUN_FROM_EMAIL', MAILGUN_SMTP_LOGIN)

if MAILGUN_SMTP_LOGIN and os.environ.get('DJANGO_EMAIL_BACKEND') is None:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'

DEFAULT_FROM_EMAIL = os.environ.get('DJANGO_DEFAULT_FROM_EMAIL', MAILGUN_FROM_EMAIL or 'Waste Management System <no-reply@wastemgmt.local>')
SERVER_EMAIL = os.environ.get('DJANGO_SERVER_EMAIL', DEFAULT_FROM_EMAIL)
EMAIL_SUBJECT_PREFIX = os.environ.get('DJANGO_EMAIL_SUBJECT_PREFIX', '[WasteMgmt] ')

if EMAIL_BACKEND.endswith('smtp.EmailBackend'):
    default_host = 'smtp.gmail.com'
    default_port = 587
    default_user = ''
    default_password = ''
    default_use_tls = True
    default_use_ssl = False

    if MAILGUN_SMTP_LOGIN:
        default_host = MAILGUN_SMTP_SERVER
        default_port = MAILGUN_SMTP_PORT
        default_user = MAILGUN_SMTP_LOGIN
        default_password = os.environ.get('MAILGUN_SMTP_PASSWORD', '')
        default_use_tls = env_bool('MAILGUN_SMTP_USE_TLS', True)
        default_use_ssl = env_bool('MAILGUN_SMTP_USE_SSL', False)

    EMAIL_HOST = os.environ.get('DJANGO_EMAIL_HOST', default_host)
    EMAIL_PORT = int(os.environ.get('DJANGO_EMAIL_PORT', default_port))
    EMAIL_HOST_USER = os.environ.get('DJANGO_EMAIL_HOST_USER', default_user)
    EMAIL_HOST_PASSWORD = os.environ.get('DJANGO_EMAIL_HOST_PASSWORD', default_password)
    EMAIL_USE_TLS = env_bool('DJANGO_EMAIL_USE_TLS', default_use_tls)
    EMAIL_USE_SSL = env_bool('DJANGO_EMAIL_USE_SSL', default_use_ssl)
    EMAIL_TIMEOUT = int(os.environ.get('DJANGO_EMAIL_TIMEOUT', 30))
else:
    EMAIL_USE_TLS = False
    EMAIL_USE_SSL = False
