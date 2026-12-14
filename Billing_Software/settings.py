
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


# Security settings

SECRET_KEY = 'YOUR_EXISTING_SECRET_KEY'
DEBUG = True
ALLOWED_HOSTS = []




INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    'apps.customer',
    'apps.product_stock',
    'apps.billing',
    'apps.payment',
    'apps.report',
    'apps.user_admin',
]


MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.locale.LocaleMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]


ROOT_URLCONF = 'Billing_Software.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'django.template.context_processors.i18n',
            ],
        },
    },
]

WSGI_APPLICATION = 'Billing_Software.wsgi.application'

AUTH_USER_MODEL = 'user_admin.User'




DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}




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



LANGUAGE_CODE = 'en'

LANGUAGES = [
    ('en', 'English'),
    ('ta', 'தமிழ்'),
]

LOCALE_PATHS = [
    BASE_DIR / 'locale',
]

USE_I18N = True


STATIC_URL = '/static/'

STATICFILES_DIRS = [
    BASE_DIR / 'static',
]

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'


EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
DEFAULT_FROM_EMAIL = 'billing@example.com'


PASSWORD_RESET_TIMEOUT = 60 * 60




AUTHENTICATION_BACKENDS = [
    'apps.user_admin.backends.EmailOrUsernameBackend',
]




SESSION_COOKIE_AGE = 30 * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG




ROLE_LANDING_PAGES = {
    'Admin': 'user_admin:dashboard',
    'Accountant': 'user_admin:dashboard',
    'Cashier': 'user_admin:dashboard',
}


# Login and logout redirects

LOGIN_URL = 'user_admin:login'
LOGIN_REDIRECT_URL = 'user_admin:dashboard'
LOGOUT_REDIRECT_URL = 'user_admin:login'


DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"