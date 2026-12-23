import base64
import hashlib
import hmac
from decimal import Decimal
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils.translation import gettext as _
from apps.orders.models import Order
from apps.orders.services import mark_paid
from .models import Payment


def sign_click(
    click_trans_id: str,
    service_id: str,
    merchant_trans_id: str,
    amount: str,
    action: str,
    sign_time: str,
) -> str:
    raw = (
        f"{click_trans_id}{service_id}{settings.CLICK_SECRET_KEY}"
        f"{merchant_trans_id}{amount}{action}{sign_time}"
    )
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def sign_uzum(order_id: str, amount: str, trans_id: str) -> str:
    raw = f"{order_id}:{amount}:{trans_id}"
    return hmac.new(
        settings.UZUM_SECRET_KEY.encode("utf-8"),
        raw.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def verify_provider_signature(provider: str, payload: dict, headers: dict = None) -> bool:
    headers = headers or {}
    if provider == Payment.Provider.CLICK:
        expected = sign_click(
            str(payload.get("click_trans_id", "")),
            str(payload.get("service_id", settings.CLICK_SERVICE_ID)),
            str(payload.get("merchant_trans_id", payload.get("order_id", ""))),
            str(payload.get("amount", "")),
            str(payload.get("action", "1")),
            str(payload.get("sign_time", "")),
        )
        provided = str(payload.get("sign_string", ""))
        return bool(provided) and hmac.compare_digest(expected, provided)

    if provider == Payment.Provider.PAYME:
        auth = headers.get("HTTP_AUTHORIZATION") or headers.get("Authorization", "")
        if not auth.startswith("Basic "):
            return False
        try:
            decoded = base64.b64decode(auth.split(" ", 1)[1]).decode("utf-8")
        except Exception:
            return False
        expected = f"Paycom:{settings.PAYME_SECRET_KEY}"
        return hmac.compare_digest(decoded, expected)

    if provider == Payment.Provider.UZUM:
        order_id = str(payload.get("order_id", ""))
        amount = str(payload.get("amount", ""))
        trans_id = str(payload.get("transaction_id", ""))
        expected = sign_uzum(order_id, amount, trans_id)
        provided = str(payload.get("signature") or headers.get("HTTP_X_SIGNATURE", ""))
        return bool(provided) and hmac.compare_digest(expected, provided)

    return False


@transaction.atomic
def process_payment_webhook(
    provider: str,
    order_id: int,
    amount,
    transaction_id: str,
    payload: dict,
    headers: dict = None,
):
    if provider not in (
        Payment.Provider.CLICK,
        Payment.Provider.PAYME,
        Payment.Provider.UZUM,
    ):
        raise ValidationError(_("Noto'g'ri to'lov tizimi."))

    if not verify_provider_signature(provider, payload, headers):
        raise PermissionDenied(_("Imzo (signature) noto'g'ri."))

    order = Order.objects.select_for_update().get(pk=order_id)
    amount_dec = Decimal(str(amount))
    if amount_dec != order.total:
        raise ValidationError(_("To'lov summasi buyurtma summasiga mos kelmadi."))

    payment = Payment.objects.filter(
        provider=provider, transaction_id=transaction_id
    ).first()
    if payment and payment.status == Payment.Status.SUCCESS:
        # Idempotent: qayta chaqiruvda ham order ikki marta to'lanmaydi
        return payment, order

    if payment is None:
        payment = Payment.objects.create(
            order=order,
            provider=provider,
            amount=amount_dec,
            status=Payment.Status.SUCCESS,
            transaction_id=transaction_id,
            raw_payload=payload,
        )
    else:
        payment.status = Payment.Status.SUCCESS
        payment.raw_payload = payload
        payment.save(update_fields=["status", "raw_payload", "updated_at"])

    order = mark_paid(order)
    return payment, order
