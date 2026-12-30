"""Settings have to be safe when nothing is configured."""

import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase

PROBE = """
import django; django.setup()
from django.conf import settings
from django.urls import Resolver404, resolve
try:
    resolve('/media/books/cover.png'); media = True
except Resolver404:
    media = False
print(settings.DEBUG, media)
"""


class ProductionDefaultsTests(SimpleTestCase):
    def load(self, **env):
        clean = {
            key: value for key, value in os.environ.items()
            if key not in ('DEBUG', 'SECRET_KEY', 'SERVE_MEDIA', 'POSTGRES_DB', 'REDIS_URL')
        }
        clean['DJANGO_SETTINGS_MODULE'] = 'bookstore.settings'
        return subprocess.run(
            [sys.executable, '-c', PROBE], env={**clean, **env},
            cwd=settings.BASE_DIR, capture_output=True, text=True,
        )

    def test_refuses_to_start_without_a_secret_key(self):
        result = self.load()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('SECRET_KEY', result.stderr)

    def test_debug_is_off_unless_asked_for(self):
        self.assertEqual(self.load(SECRET_KEY='x').stdout.split(), ['False', 'False'])

    def test_debug_mode_needs_no_secret_key_and_serves_media(self):
        self.assertEqual(self.load(DEBUG='1').stdout.split(), ['True', 'True'])

    def test_media_can_be_served_with_debug_off(self):
        result = self.load(SECRET_KEY='x', SERVE_MEDIA='1')
        self.assertEqual(result.stdout.split(), ['False', 'True'])
