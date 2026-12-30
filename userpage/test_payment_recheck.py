"""Cancelling and rechecking online orders. All gateway HTTP mocked."""

from decimal import Decimal
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from userpage import payments

from .models import Cart, Order
from .test_payments import GATEWAY_SETTINGS, make_book, make_buyer


@override_settings(**GATEWAY_SETTINGS)
class CancelOrderTests(TestCase):
    def setUp(self):
        self.buyer = make_buyer()
        self.book = make_book()
        self.client.force_login(self.buyer)
        # Never reach the real gateway from tests.
        patcher = mock.patch.object(payments, 'esewa_status_check', return_value='NOT_FOUND')
        self.status_check = patcher.start()
        self.addCleanup(patcher.stop)

    def _unpaid_esewa_order(self, user=None):
        return Order.objects.create(
            book=self.book, user=user or self.buyer, quantity=1,
            total_price=Decimal('19.99'), payment_method=Order.PAYMENT_ESEWA,
            payment_ref='order-cancel-1', contact_no='+9779800000000',
            address='Kathmandu', status=Order.STATUS_PENDING, payment_status=False,
        )

    def test_cancel_unpaid_online_order(self):
        order = self._unpaid_esewa_order()
        resp = self.client.post(reverse('cancel-order', args=[order.id]))
        self.assertRedirects(resp, reverse('myorders'))
        self.assertFalse(Order.objects.filter(pk=order.pk).exists())

    def test_cancel_keeps_an_order_the_gateway_says_is_paid(self):
        self.status_check.return_value = 'COMPLETE'
        order = self._unpaid_esewa_order()
        self.client.post(reverse('cancel-order', args=[order.id]))
        order.refresh_from_db()
        self.assertTrue(order.payment_status)

    def test_check_payment_marks_a_completed_order_paid(self):
        self.status_check.return_value = 'COMPLETE'
        order = self._unpaid_esewa_order()
        resp = self.client.post(reverse('check-payment', args=[order.id]))
        self.assertRedirects(resp, reverse('myorders'))
        order.refresh_from_db()
        self.assertTrue(order.payment_status)

    def test_check_payment_leaves_an_unconfirmed_order_unpaid(self):
        for answer in (None, 'PENDING'):
            self.status_check.return_value = answer
            order = self._unpaid_esewa_order()
            self.client.post(reverse('check-payment', args=[order.id]))
            order.refresh_from_db()
            self.assertFalse(order.payment_status)

    def test_check_payment_only_for_your_own_order(self):
        order = self._unpaid_esewa_order(user=make_buyer('other'))
        resp = self.client.post(reverse('check-payment', args=[order.id]))
        self.assertEqual(resp.status_code, 404)

    def test_confirming_payment_does_not_undo_delivery(self):
        self.status_check.return_value = 'COMPLETE'
        order = self._unpaid_esewa_order()
        order.status = Order.STATUS_DELIVERED
        order.save(update_fields=['status'])
        self.client.post(reverse('check-payment', args=[order.id]))
        order.refresh_from_db()
        self.assertTrue(order.payment_status)
        self.assertEqual(order.status, Order.STATUS_DELIVERED)

    def test_cancel_keeps_an_order_whose_payment_is_in_progress(self):
        for answer in ('PENDING', 'AMBIGUOUS'):
            self.status_check.return_value = answer
            order = self._unpaid_esewa_order()
            self.client.post(reverse('cancel-order', args=[order.id]))
            self.assertTrue(Order.objects.filter(pk=order.pk).exists(), answer)

    def test_cancel_survives_a_malformed_status(self):
        self.status_check.return_value = []
        order = self._unpaid_esewa_order()
        resp = self.client.post(reverse('cancel-order', args=[order.id]))
        self.assertRedirects(resp, reverse('myorders'))

    def test_cancel_does_not_delete_an_order_paid_in_the_meantime(self):
        order = self._unpaid_esewa_order()

        def paid_while_asking(*args):
            Order.objects.filter(pk=order.pk).update(payment_status=True)
            return 'NOT_FOUND'

        self.status_check.side_effect = paid_while_asking
        self.client.post(reverse('cancel-order', args=[order.id]))
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())

    def test_late_confirmation_leaves_a_cart_item_added_after_the_order(self):
        self.status_check.return_value = 'COMPLETE'
        order = self._unpaid_esewa_order()
        later = Cart.objects.create(user=self.buyer, book=self.book)
        self.client.post(reverse('check-payment', args=[order.id]))
        self.assertTrue(Cart.objects.filter(pk=later.pk).exists())

    def test_cancel_requires_post(self):
        order = self._unpaid_esewa_order()
        self.assertEqual(
            self.client.get(reverse('cancel-order', args=[order.id])).status_code, 405
        )
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())

    def test_cannot_cancel_paid_order(self):
        order = self._unpaid_esewa_order()
        order.payment_status = True
        order.save(update_fields=['payment_status'])
        resp = self.client.post(reverse('cancel-order', args=[order.id]))
        self.assertEqual(resp.status_code, 404)
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())

    def test_cannot_cancel_cod_order(self):
        order = self._unpaid_esewa_order()
        order.payment_method = Order.PAYMENT_COD
        order.save(update_fields=['payment_method'])
        resp = self.client.post(reverse('cancel-order', args=[order.id]))
        self.assertEqual(resp.status_code, 404)
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())

    def test_cannot_cancel_other_users_order(self):
        other = make_buyer('other')
        order = self._unpaid_esewa_order(user=other)
        resp = self.client.post(reverse('cancel-order', args=[order.id]))
        self.assertEqual(resp.status_code, 404)
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())
