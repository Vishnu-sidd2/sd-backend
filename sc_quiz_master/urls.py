from django.urls import path
from . import views

urlpatterns = [
    path('generate-test-paper/', views.GenerateTestPaperView.as_view(), name='generate_test_paper'),
    path('generate_test_paper/', views.GenerateTestPaperView.as_view(), name='generate_test_paper_alt'),  # Alternative URL with underscore
    path('download-quiz-file/<path:filename>/', views.DownloadQuizFileView.as_view(), name='download_quiz_file'),
    path('test-equation/', views.test_equation, name='test_equation'),
]
