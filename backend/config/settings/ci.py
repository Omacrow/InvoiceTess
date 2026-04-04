"""
CI settings: inherits base (reads DATABASE_URL from env for PostgreSQL),
adds synchronous Celery so tasks run inline during pytest.
"""
from .base import *  # noqa: F401,F403

import tempfile  # noqa: E402

DEBUG = True
ALLOWED_HOSTS = ['*']

# Run tasks synchronously — no broker needed in CI
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# Isolated media root so test uploads don't pollute real storage
MEDIA_ROOT = tempfile.mkdtemp()
