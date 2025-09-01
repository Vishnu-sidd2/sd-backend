from pathlib import Path
from decouple import config  # type: ignore
import os
import logging
import sys

# Base directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Security
SECRET_KEY = 'django-insecure-i%*-ug1#r@bf*jq-=^9ohil6)&3jk(c_63hfwnj=(7)7utf^%m'
DEBUG = False
# ALLOWED_HOSTS = ['localhost', '127.0.0.1', '[::1]', '0.0.0.0']
ALLOWED_HOSTS = ['*']

# Installed apps
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'sc_quiz_master',
    'sc_ai_corrector',
    'sc_ai_video_generator',
    # Third-party
    'rest_framework',
    'drf_yasg',
    'corsheaders',
    'teacher_dashboard',
]

# Middleware
MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',  # ✅ Moved to top    
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# URL config
ROOT_URLCONF = 'sc_ai_admin.urls'

# Templates
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

# WSGI
WSGI_APPLICATION = 'sc_ai_admin.wsgi.application'

# Database
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# Password validators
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

# Language and timezone
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# Static and media
STATIC_URL = 'static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

# Primary key
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# OpenAI Key
OPENAI_API_KEY = config("OPENAI_API_KEY")

# ✅ REST Framework config to disable authentication globally
REST_FRAMEWORK = {
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.AllowAny',
    ],
    'DEFAULT_AUTHENTICATION_CLASSES': [],  # No login required
}

# ✅ CORS config
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",  # React or other frontend
    "http://127.0.0.1:8000",  # change this for every instance restart React or other frontend

]
CORS_ALLOW_CREDENTIALS = True
from decouple import config
SC_DB_URL = config("SC_DB_URL")
print(f"SC_DB_URL: {SC_DB_URL}")
# Media files (user-uploaded files)
MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

# Ensure media directories exist
os.makedirs(MEDIA_ROOT, exist_ok=True)
os.makedirs(os.path.join(MEDIA_ROOT, 'equations'), exist_ok=True)
os.makedirs(os.path.join(MEDIA_ROOT, 'generated_test_papers'), exist_ok=True)

# Media base URL from environment variable or default to MEDIA_URL
MEDIA_BASE_URL = config("MEDIA_BASE_URL", default=MEDIA_URL)

# Increase upload size limits (50MB)
DATA_UPLOAD_MAX_MEMORY_SIZE = 52428800  # 50 MB (in bytes)
FILE_UPLOAD_MAX_MEMORY_SIZE = 52428800  # 50 MB (in bytes)

# --- LOGGING CONFIGURATION START ---
# Define the directory for logs
LOG_DIR = os.path.join(BASE_DIR, 'logs')
os.makedirs(LOG_DIR, exist_ok=True)  # Ensure the log directory exists

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False, # Keep Django's default loggers

    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {asctime} {name} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'simple',
        },
        'file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': os.path.join(LOG_DIR, 'debug.log'), # Log file path
            'maxBytes': 1024 * 1024 * 10,  # 10 MB
            'backupCount': 5, # Keep up to 5 old log files
            'formatter': 'verbose',
        },
        'error_file': { # A separate file for ERROR level and higher
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': os.path.join(LOG_DIR, 'errors.log'),
            'maxBytes': 1024 * 1024 * 5,  # 5 MB
            'backupCount': 3,
            'formatter': 'verbose',
            'level': 'ERROR', # Only log ERROR and CRITICAL messages to this file
        },
    },
    'loggers': {
        '': { # This is the root logger, catches all messages from anywhere
            'handlers': ['console', 'file', 'error_file'],
            'level': 'WARNING', # Default level for anything not specifically configured
            'propagate': True, # Allow logs to propagate up to parent loggers (e.g., root)
        },
        'django': { # Logger for Django's own messages
            'handlers': ['console', 'file', 'error_file'],
            'level': 'INFO', # Keep INFO for general Django activity
            'propagate': False, # Prevent duplication with root logger
        },
        # You should define loggers for your individual apps here
        'sc_quiz_master': {
            'handlers': ['console', 'file', 'error_file'],
            'level': 'DEBUG', # Detailed logging for your app
            'propagate': False,
        },
        'django.utils': {
            'handlers': ['file', 'error_file'],
            'level': 'INFO',
            'propagate': False,
        },
        'sc_ai_corrector': {
            'handlers': ['console', 'file', 'error_file'],
            'level': 'DEBUG', # Detailed logging for your app
            'propagate': False,
        },
        'sc_ai_video_generator': {
            'handlers': ['console', 'file', 'error_file'],
            'level': 'DEBUG', # Detailed logging for your app
            'propagate': False,
        },
        'AnswerWithQuestionEvaluationView': { # Specific logger for your view if it's in its own file/module
            'handlers': ['console', 'file', 'error_file'],
            'level': 'DEBUG', # Very detailed logging for this specific view
            'propagate': False,
        },
        # Add more loggers for other apps like 'teacher_dashboard' if needed
        'teacher_dashboard': {
            'handlers': ['console', 'file', 'error_file'],
            'level': 'DEBUG',
            'propagate': False,
        },
        # You might also want to set levels for third-party libraries to reduce noise
        'requests': { # Example: requests library can be noisy
            'handlers': ['console', 'file'],
            'level': 'WARNING',
            'propagate': False,
        },
        'urllib3': { # Often used by requests, can be noisy
            'handlers': ['console', 'file'],
            'level': 'WARNING',
            'propagate': False,
        },
        'matplotlib': { # Can be very verbose
            'handlers': ['console', 'file'],
            'level': 'WARNING',
            'propagate': False,
        },
    },
}
# --- LOGGING CONFIGURATION END ---