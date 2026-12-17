from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.urls import reverse
from .models import CashbackTransaction
from .services import get_balance, get_pending_balance


@login_required
def wallet_view(request):
    referral_url = request.build_absolute_uri(
        reverse("referral_link", args=[request.user.referral_code])
    )
    transactions = CashbackTransaction.objects.filter(user=request.user).select_related(
        "order", "from_user"
    )
    invited_count = request.user.invited_users.count()
    return render(
        request,
        "cashback/wallet.html",
        {
            "balance": get_balance(request.user),
            "pending_balance": get_pending_balance(request.user),
            "referral_url": referral_url,
            "transactions": transactions,
            "invited_count": invited_count,
        },
    )
