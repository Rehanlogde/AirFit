from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = 'airfit-local-synthetic-course-project-only'
DEBUG = True  # Local classroom demo only; not production settings.
ALLOWED_HOSTS = ['localhost', '127.0.0.1', 'testserver']
INSTALLED_APPS = ['django.contrib.staticfiles', 'dashboard']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware', 'django.middleware.common.CommonMiddleware', 'django.middleware.csrf.CsrfViewMiddleware', 'django.middleware.clickjacking.XFrameOptionsMiddleware']
ROOT_URLCONF = 'airfit.urls'
TEMPLATES = [{'BACKEND': 'django.template.backends.django.DjangoTemplates', 'DIRS': [], 'APP_DIRS': True, 'OPTIONS': {}}]
WSGI_APPLICATION = 'airfit.wsgi.application'
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3'}}
TIME_ZONE = 'Asia/Kolkata'
USE_TZ = True
STATIC_URL = 'static/'
DATA_DIR = BASE_DIR / 'data'
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {'airfit': {'format': '%(asctime)s %(levelname)s [AirFit] %(message)s', 'datefmt': '%H:%M:%S'}},
    'handlers': {'console': {'class': 'logging.StreamHandler', 'formatter': 'airfit'}},
    'loggers': {'dashboard': {'handlers': ['console'], 'level': 'INFO', 'propagate': False}},
}
