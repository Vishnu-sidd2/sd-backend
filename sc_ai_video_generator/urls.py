from django.urls import path
from .views import GenerateVideoView  # Import your API views


urlpatterns = [
    path("gpt/", GenerateVideoView.as_view(), name="gpt-api"),
]