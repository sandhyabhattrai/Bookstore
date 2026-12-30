import shutil
import tempfile
from io import StringIO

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

    def test_refuses_outside_debug_mode(self):
        with self.assertRaises(CommandError):
            call_command('demo_data', stdout=StringIO())
        self.assertEqual(self.counts(), [0, 0, 0, 0])
