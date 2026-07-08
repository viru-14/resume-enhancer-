"""Root URL configuration.

All API routes are versioned under /api/v1/ from day one; v2 mounts alongside
without breaking existing clients. Non-DRF errors (bad routes, crashes outside
views) go through the JSON envelope handlers below — this backend never serves
an HTML error page to API clients.
"""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from apps.common import error_views

api_v1_patterns = [
    path("auth/", include("apps.accounts.urls")),
    path("", include("apps.common.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1_patterns)),
]

if settings.DEBUG:
    from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

    urlpatterns += [
        path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
        path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="api-docs"),
    ]

handler400 = error_views.bad_request
handler403 = error_views.permission_denied
handler404 = error_views.not_found
handler500 = error_views.server_error
