from decimal import Decimal
from .models import DeliveryRate


def calculate_delivery_cost(region, weight_grams: int):
    if region is None:
        return Decimal("0"), None
    rate = DeliveryRate.objects.filter(region=region).first()
    if rate is None:
        return Decimal("0"), None
    return Decimal(rate.cost_for(weight_grams)), rate


def create_shipment(order):
    """BTS API integratsiyasi uchun adapter.
    MVP da treking raqam admin paneldan qo'lda kiritiladi."""
    return order.bts_tracking
