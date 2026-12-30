import os
import shutil
import subprocess
import sys
import tempfile
from io import StringIO

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from books.models import Book

from .models import Cart, Order


class DemoDataTests(TestCase):
    def setUp(self):
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)

    def counts(self):
        return [m.objects.count() for m in (Book, User, Cart, Order)]

    def test_fills_an_empty_store_and_is_safe_to_repeat(self):
        call_command('demo_data', force=True, stdout=StringIO())
        first = self.counts()
        call_command('demo_data', force=True, stdout=StringIO())
        self.assertEqual(self.counts(), first)
        self.assertEqual(first, [8, 2, 2, 2])
        self.assertTrue(self.client.login(username='demo_staff', password='Demo-pass-123'))

    def test_leaves_a_real_account_with_a_demo_name_alone(self):
        User.objects.create_user('demo_buyer', email='someone@example.com', password='x-Secret-123')
        with self.assertRaises(CommandError):
            call_command('demo_data', force=True, stdout=StringIO())
        self.assertEqual(self.counts(), [0, 1, 0, 0])

    def test_manage_py_keeps_debug_off_for_a_configured_deployment(self):
        env = {k: v for k, v in os.environ.items() if k != 'DEBUG'}
        env['SECRET_KEY'] = 'a-deployment-key'
        result = subprocess.run(
            [sys.executable, 'manage.py', 'shell', '-c',
             'from django.conf import settings; print(settings.DEBUG)'],
            cwd=settings.BASE_DIR, env=env, capture_output=True, text=True,
        )
        self.assertEqual(result.stdout.strip().splitlines()[-1], 'False', result.stderr)

    def test_refuses_outside_debug_mode(self):
        with self.assertRaises(CommandError):
            call_command('demo_data', stdout=StringIO())
        self.assertEqual(self.counts(), [0, 0, 0, 0])
