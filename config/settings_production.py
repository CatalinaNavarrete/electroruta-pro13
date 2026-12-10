"""Ajustes exclusivos de producción para ElectroRuta en Render."""
import os

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

from .settings import *  # noqa: F401,F403


def env_required(name):
    value = os.getenv(name, '').strip()
    if not value:
        raise ImproperlyConfigured(f'Falta la variable de entorno {name} en Render.')
    return value


SECRET_KEY = env_required('SECRET_KEY')
DATABASE_URL = env_required('DATABASE_URL')
DEBUG = False

render_host = os.getenv('RENDER_EXTERNAL_HOSTNAME', '').strip()
extra_hosts = [host.strip() for host in os.getenv('DJANGO_ALLOWED_HOSTS', '').split(',') if host.strip()]
ALLOWED_HOSTS = ([render_host] if render_host else []) + extra_hosts
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured('Configura DJANGO_ALLOWED_HOSTS o RENDER_EXTERNAL_HOSTNAME.')

CSRF_TRUSTED_ORIGINS = [f'https://{host}' for host in ALLOWED_HOSTS if host != 'localhost' and host != '127.0.0.1']

DATABASES = {
    'default': dj_database_url.parse(
        DATABASE_URL,
        conn_max_age=60,
        conn_health_checks=True,
        ssl_require=True,
    )
}

MIDDLEWARE = [
    MIDDLEWARE[0],
    'whitenoise.middleware.WhiteNoiseMiddleware',
    *MIDDLEWARE[1:],
]
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}

SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 3600
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
X_FRAME_OPTIONS = 'DENY'
