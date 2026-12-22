from django.conf import settings
from django.conf.urls.static import static
from .urls_public import urlpatterns as public_urlpatterns

urlpatterns = list(public_urlpatterns)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
