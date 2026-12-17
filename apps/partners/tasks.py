from celery import shared_task
from .services import release_partner_earnings


@shared_task
def release():
    return release_partner_earnings()
