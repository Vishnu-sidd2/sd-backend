from django.contrib import admin
from django.urls import path, include, re_path  # ✅ Import `include`
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from .views import home # ✅ Import the new homepage view


# ✅ Swagger Documentation Setup
schema_view = get_schema_view(
    openapi.Info(
        title="AI API Docs",
        default_version="v1",
        description="API documentation for AI-powered apps",
        terms_of_service="https://www.example.com/terms/",
        contact=openapi.Contact(email="support@example.com"),
        license=openapi.License(name="MIT License"),
    ),
    public=True,
    permission_classes=[permissions.AllowAny],
)

urlpatterns = [
    # Admin URL
    path("admin/", admin.site.urls),

    # Root URL -> Home page
    path("", home, name="home"),  # This will map the root path to the home view

    # Include sub-apps
    path("quiz/", include("sc_quiz_master.urls")),  # Quiz-related paths
    path("corrector/", include("sc_ai_corrector.urls")),  # Quiz correction paths
    path("video/", include("sc_ai_video_generator.urls")),  # Video generation paths
    path("teacher-dashboard/", include("teacher_dashboard.urls")),  # Video generation paths

    

    # Swagger documentation paths
    path("swagger/", schema_view.with_ui("swagger", cache_timeout=0), name="schema-swagger-ui"),
    path("redoc/", schema_view.with_ui("redoc", cache_timeout=0), name="schema-redoc"),
]

# Serve Media Files in Development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
else:
    # In production, serve media files through the web server directly
    urlpatterns += [
        re_path(r'^media/(?P<path>.*)$', serve, {
            'document_root': settings.MEDIA_ROOT,
        }),
    ]