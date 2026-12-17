from apps.cashback.services import get_balance
from apps.catalog.models import Category
from .models import Region


def get_current_region(request):
    region_id = request.session.get("region_id")
    if region_id:
        region = Region.objects.filter(pk=region_id).first()
        if region:
            return region
    if (
        not request.session.get("region_manual")
        and request.user.is_authenticated
        and request.user.region_id
    ):
        return request.user.region
    return None


def region_context(request):
    current_region = get_current_region(request)
    auto_checked = bool(
        request.session.get("region_auto_checked")
        or request.session.get("region_manual")
        or current_region is not None
    )
    return {
        "all_regions": Region.objects.all(),
        "current_region": current_region,
        "region_auto_checked": auto_checked,
        "header_categories": Category.objects.filter(parent__isnull=True)[:10],
        "user_cashback_balance": get_balance(request.user)
        if request.user.is_authenticated
        else 0,
    }
