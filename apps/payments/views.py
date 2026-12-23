import json
import uuid
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from apps.orders.models import Order
from .models import Payment
from .services import process_payment_webhook, sign_uzum


@login_required
def payment_start(request, order_id):
    order = get_object_or_404(Order, pk=order_id, user=request.user)
    if order.status != Order.Status.NEW:
        return redirect("orders:order_detail", order_id=order.pk)

    if request.method == "POST" and settings.DEBUG and request.POST.get("simulate") == "1":
        provider = request.POST.get("provider", Payment.Provider.PAYME)
        if provider not in (
            Payment.Provider.CLICK,
            Payment.Provider.PAYME,
            Payment.Provider.UZUM,
        ):
            provider = Payment.Provider.UZUM
        tx_id = f"TEST-{uuid.uuid4().hex[:10].upper()}"
        sig = sign_uzum(str(order.pk), str(order.total), tx_id)
        payload = {
            "order_id": order.pk,
            "amount": str(order.total),
            "transaction_id": tx_id,
            "signature": sig,
        }
        # Test rejimida signed Uzum/selected webhook orqali tasdiqlash
        process_payment_webhook(
            provider=Payment.Provider.UZUM,
            order_id=order.pk,
            amount=order.total,
            transaction_id=tx_id,
            payload=payload,
        )
        # Agar user boshqa provayder tanlagan bo'lsa, Payment yozuvida provayder nomini saqlash:
        Payment.objects.filter(transaction_id=tx_id).update(provider=provider)
        messages.success(request, _("Buyurtma #%(id)s to'lovi tasdiqlandi!") % {"id": order.pk})
        return redirect("orders:order_detail", order_id=order.pk)

    return render(
        request,
        "payments/start.html",
        {
            "order": order,
            "providers": Payment.Provider.choices,
            "debug_mode": settings.DEBUG,
        },
    )


@csrf_exempt
@require_POST
def payment_webhook(request, provider):
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        payload = request.POST.dict()

    order_id = payload.get("order_id") or payload.get("merchant_trans_id")
    amount = payload.get("amount")
    transaction_id = payload.get("transaction_id") or payload.get("click_trans_id") or payload.get("id") or ""

    if not order_id or amount is None or not transaction_id:
        return JsonResponse({"ok": False, "error": _("Majburiy maydonlar yetishmaydi.")}, status=400)

    try:
        payment, order = process_payment_webhook(
            provider=provider,
            order_id=int(order_id),
            amount=amount,
            transaction_id=str(transaction_id),
            payload=payload,
            headers=request.META,
        )
        return JsonResponse(
            {
                "ok": True,
                "payment_id": payment.id,
                "order_id": order.id,
                "order_status": order.status,
            }
        )
    except PermissionDenied as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=403)
    except Order.DoesNotExist:
        return JsonResponse({"ok": False, "error": _("Buyurtma topilmadi.")}, status=404)
    except (ValidationError, ValueError) as exc:
        msg = getattr(exc, "message", str(exc))
        return JsonResponse({"ok": False, "error": msg}, status=400)
