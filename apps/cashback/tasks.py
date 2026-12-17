from celery import shared_task
from .services import release_pending


@shared_task
def release():
    return release_pending()
