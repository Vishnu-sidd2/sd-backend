from django.urls import path
from .views import AnswerSheetEvaluationView, AnswerWithQuestionEvaluationView_without_matpolotlib,AnswerWithQuestionEvaluationView,ExcelTabNamesView,ExcelTabDataView
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path("evaluate-quiz/", AnswerSheetEvaluationView.as_view(), name="evaluate_quiz"),
    path("evaluate-q-a-s/", AnswerWithQuestionEvaluationView.as_view(), name="evaluate_quiz_with_question"),
    path("evaluate-without-matplotlib/", AnswerWithQuestionEvaluationView_without_matpolotlib.as_view(), name="evaluate_quiz_without_matplotlib"),
    path("get-tab-names/", ExcelTabNamesView.as_view(), name="get-tab-names"),
    path("get-tab-data/", ExcelTabDataView.as_view(), name="get-tab-data"),

]+ static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
# Serve media files during development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)