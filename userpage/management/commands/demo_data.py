"""Fill an empty store with demo books, users and orders."""

import datetime
import io
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from PIL import Image, ImageDraw, ImageFont

from books.models import Book, Category
from userpage.models import Cart, Order

PASSWORD = 'Demo-pass-123'
BOOKS = [
    ('Muna Madan', 'Laxmi Prasad Devkota', '150.00', 'Poetry', '#7a2e2e'),
    ('Shirishko Phool', 'Parijat', '275.00', 'Fiction', '#2f4a6d'),
    ('Seto Bagh', 'Diamond Shumsher', '450.00', 'Fiction', '#355e4b'),
    ('Palpasa Cafe', 'Narayan Wagle', '395.00', 'Fiction', '#8a5a1f'),
    ('Karnali Blues', 'Buddhisagar', '525.00', 'Fiction', '#1f5c66'),
    ('China Harayeko Manchhe', 'Hari Bansha Acharya', '600.00', 'Biography', '#4b3566'),
    ('Sumnima', 'B. P. Koirala', '250.00', 'Fiction', '#5c3a2e'),
    ('Jiwan Kada Ki Phool', 'Jhamak Ghimire', '350.00', 'Biography', '#6d2f4f'),
]


def _cover(title, author, color):
    image = Image.new('RGB', (400, 600), color)
    draw = ImageDraw.Draw(image)
    draw.rectangle([24, 24, 376, 576], outline='#f4ecd8', width=3)
    for line, word in enumerate(title.split()):
        draw.text((200, 180 + 58 * line), word, font=ImageFont.load_default(46),
                  fill='#f4ecd8', anchor='mm')
    draw.text((200, 520), author, font=ImageFont.load_default(24), fill='#f4ecd8', anchor='mm')
    buffer = io.BytesIO()
    image.save(buffer, 'PNG')
    return ContentFile(buffer.getvalue())


def _book(name, author, price, category_name, color):
    book = Book.objects.filter(name=name).first()
    if book:
        return book
    category, _ = Category.objects.get_or_create(category_name=category_name)
    book = Book(name=name, author=author, price=Decimal(price), category=category,
                description=f'{name} by {author}. Demo catalog entry.',
                published_date=datetime.date(2020, 1, 1))
    book.image.save(name.replace(' ', '_') + '.png', _cover(name, author, color), save=False)
    book.save()
    return book


def _email(username):
    """Marks an account as one this command created."""
    return f'{username}@example.invalid'


def _user(username, **extra):
    user = User.objects.filter(username=username).first()
    return user or User.objects.create_user(
        username, email=_email(username), password=PASSWORD, **extra
    )


class Command(BaseCommand):
    help = 'Add demo books, a buyer and a staff account. The passwords are public.'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true', help='Run with debug off.')

    def handle(self, *args, **options):
        if not (settings.DEBUG or options['force']):
            raise CommandError('Demo accounts have public passwords. Use DEBUG=1 or --force.')
        for name in ('demo_buyer', 'demo_staff'):
            if User.objects.filter(username=name).exclude(email=_email(name)).exists():
                raise CommandError(f'{name} is a real account here. Rename it first.')
        books = [_book(*row) for row in BOOKS]
        buyer = _user('demo_buyer')
        _user('demo_staff', is_staff=True)
        if not Order.objects.filter(user=buyer).exists():
            for book in books[1:3]:
                Cart.objects.get_or_create(user=buyer, book=book)
            for book, quantity, status in [(books[0], 2, Order.STATUS_DELIVERED),
                                           (books[4], 1, Order.STATUS_PENDING)]:
                Order.objects.create(
                    user=buyer, book=book, quantity=quantity, total_price=book.price * quantity,
                    status=status, contact_no='+977 9800000000', address='Kathmandu (demo)',
                )
        self.stdout.write(f'Demo data ready: demo_buyer and demo_staff, password {PASSWORD}')
