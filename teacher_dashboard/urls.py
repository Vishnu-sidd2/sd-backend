from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'teachers-crud', views.TeacherViewSet, basename='teachers-crud')
router.register(r'subjects', views.SubjectViewSet)
router.register(r'students', views.StudentViewSet)
router.register(r'ai-recommendations', views.AIRecommendationViewSet)
router.register(r'parent-feedback', views.ParentFeedbackViewSet)

urlpatterns = [
    # Teacher selection endpoints (put first to avoid conflicts)
    path('teachers/all/', views.get_all_teachers, name='all-teachers'),

    # Dashboard specific endpoints
    path('dashboard/stats/', views.dashboard_stats, name='dashboard-stats'),
    path('dashboard/teacher-profile/', views.teacher_profile, name='teacher-profile'),
    path('dashboard/teacher-subjects/', views.teacher_subjects, name='teacher-subjects'),
    path('dashboard/students-ai-insights/', views.students_with_ai_insights, name='students-ai-insights'),
    path('dashboard/performance-trends/', views.performance_trends, name='performance-trends'),
    path('dashboard/ai-recommendations/', views.ai_recommendations, name='ai-recommendations'),
    path('dashboard/parent-feedback/', views.parent_feedback_list, name='parent-feedback'),
    path('dashboard/topic-difficulties/', views.topic_difficulties, name='topic-difficulties'),
    path('dashboard/monthly-test-stats/', views.monthly_test_stats, name='monthly-test-stats'),

    # Include router URLs last
    path('', include(router.urls)),
]
