"""Views for online orders: gateway returns, rechecks and cancellation."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.auth import user_only

from . import payments
from .models import Cart, Order


def _gateway_status(order):
    """Ask the gateway about an online order: (paid, status or None if unreachable)."""
    if order.payment_method == Order.PAYMENT_ESEWA:
        status = payments.esewa_status_check(
            payments.esewa_config()['merchant_code'], str(order.total_price), order.payment_ref
        )
        return status == 'COMPLETE', status
    status = payments.khalti_lookup(order.payment_ref, int(order.total_price * 100))
    return status == 'Completed', status


# Answers that mean money may still move, so the order has to stay.
IN_PROGRESS = ('PENDING', 'AMBIGUOUS', 'Pending')  # a tuple: replies may be any type


def _unpaid_online_order(request, order_id):
    return get_object_or_404(
        Order, id=order_id, user=request.user, payment_status=False,
        payment_method__in=[Order.PAYMENT_ESEWA, Order.PAYMENT_KHALTI],
    )


def _complete_online_order(order):
    """Mark a verified online order paid and clear its cart row, once."""
    newly_paid = Order.objects.filter(pk=order.pk, payment_status=False).update(
        payment_status=True
    )
    if newly_paid:
        # A cart row added after the order is a separate purchase.
        Cart.objects.filter(
            user=order.user, book=order.book, created_at__lte=order.ordered_at
        ).delete()


@login_required
@user_only
@require_POST
def cancel_order(request, order_id):
    """Cancel your own unpaid online order (gateway cancelled, geolocked, etc).

    COD and already-paid orders are not cancellable here — 404 otherwise.
    The cart row was kept for online orders, so buyers can simply retry.
    An order the gateway reports as paid is confirmed instead of deleted.
    """
    order = _unpaid_online_order(request, order_id)
    paid, status = _gateway_status(order)
    if paid:
        _complete_online_order(order)
        messages.add_message(
            request, messages.ERROR,
            'This order was already paid, so it was confirmed instead of cancelled.',
        )
        return redirect(reverse('myorders'))
    if status in IN_PROGRESS:
        messages.add_message(
            request, messages.ERROR,
            f'{order.payment_method} still shows this payment in progress. '
            'Check it again in a few minutes.',
        )
        return redirect(reverse('myorders'))
    # Conditional, so a payment confirmed while we were asking is never deleted.
    if Order.objects.filter(pk=order.pk, payment_status=False).delete()[0]:
        messages.add_message(request, messages.SUCCESS, 'Pending online payment cancelled.')
    return redirect(reverse('myorders'))


@login_required
@user_only
@require_POST
def check_payment(request, order_id):
    """Ask the gateway again about an online order that was never confirmed."""
    order = _unpaid_online_order(request, order_id)
    paid, status = _gateway_status(order)
    if paid:
        _complete_online_order(order)
        messages.add_message(request, messages.SUCCESS, 'Payment confirmed.')
    elif status is None:
        messages.add_message(
            request, messages.ERROR,
            f'Could not reach {order.payment_method}. Please try again later.',
        )
    else:
        messages.add_message(
            request, messages.ERROR,
            f'{order.payment_method} reports status: {status}. The order is still unpaid.',
        )
    return redirect(reverse('myorders'))


@login_required
@user_only
def esewa_success(request):
    """eSewa redirect target: verify signature + status, then confirm."""
    payload = payments.esewa_decode_callback(request.GET.get('data', ''))
    if payload is None:
        messages.add_message(request, messages.ERROR, 'Invalid payment response from eSewa.')
        return redirect(reverse('myorders'))
    order = Order.objects.filter(
        payment_ref=payload.get('transaction_uuid', ''),
        payment_method=Order.PAYMENT_ESEWA,
    ).first()
    if order is None or order.user_id != request.user.id:
        messages.add_message(request, messages.ERROR, 'Order not found for this payment.')
        return redirect(reverse('myorders'))
    if not payments.esewa_verify_signature(payload):
        messages.add_message(request, messages.ERROR, 'Payment verification failed (bad signature).')
        return redirect(reverse('myorders'))
    # Only eSewa's own answer, for our merchant code and total, marks an order paid.
    status = payments.esewa_status_check(
        payments.esewa_config()['merchant_code'], str(order.total_price), order.payment_ref
    )
    if status is None:
        messages.add_message(
            request, messages.ERROR,
            'Could not confirm the payment with eSewa. Your order is still unpaid. '
            'If money was deducted, do not pay again or cancel; contact the store.',
        )
        return redirect(reverse('myorders'))
    if status != 'COMPLETE':
        messages.add_message(request, messages.ERROR, f'eSewa reports status: {status}.')
        return redirect(reverse('myorders'))
    _complete_online_order(order)
    messages.add_message(request, messages.SUCCESS, 'eSewa payment verified. Order placed successfully.')
    return redirect(reverse('myorders'))


@login_required
@user_only
def esewa_failure(request):
    messages.add_message(request, messages.ERROR, 'eSewa payment failed or was cancelled. Your order is still pending.')
    return redirect(reverse('myorders'))


@login_required
@user_only
def khalti_return(request):
    """Khalti redirect target: look up pidx, confirm only on Completed."""
    pidx = request.GET.get('pidx', '')
    if not pidx:
        messages.add_message(request, messages.ERROR, 'Khalti payment was cancelled.')
        return redirect(reverse('myorders'))
    order = Order.objects.filter(
        payment_ref=pidx, payment_method=Order.PAYMENT_KHALTI
    ).first()
    if order is None or order.user_id != request.user.id:
        messages.add_message(request, messages.ERROR, 'Order not found for this payment.')
        return redirect(reverse('myorders'))
    if _gateway_status(order)[0]:
        _complete_online_order(order)
        messages.add_message(request, messages.SUCCESS, 'Khalti payment verified. Order placed successfully.')
    else:
        messages.add_message(request, messages.ERROR, 'Khalti payment not completed. Your order is still pending.')
    return redirect(reverse('myorders'))
