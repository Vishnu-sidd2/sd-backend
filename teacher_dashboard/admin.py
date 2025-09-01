from django.contrib import admin
from .models import (
    Teacher, Subject, Grade, TeacherSubject, Student, StudentSubject,
    Assessment, StudentAssessment, AIRecommendation, RecommendationImplementation,
    ParentFeedback, TopicDifficulty, TeacherInsight
)

@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    list_display = ['teacher_id', 'get_full_name', 'department', 'experience', 'join_date']
    list_filter = ['department', 'join_date']
    search_fields = ['teacher_id', 'user__first_name', 'user__last_name']
    
    def get_full_name(self, obj):
        return f"{obj.user.first_name} {obj.user.last_name}"
    get_full_name.short_description = 'Full Name'

@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ['name', 'description']
    search_fields = ['name']

@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    list_display = ['get_display_name', 'description']
    search_fields = ['class_number', 'section']
    list_filter = ['class_number']
    
    def get_display_name(self, obj):
        return f"Class {obj.class_number}{obj.section}"
    get_display_name.short_description = 'Class'

@admin.register(TeacherSubject)
class TeacherSubjectAdmin(admin.ModelAdmin):
    list_display = ['teacher', 'subject', 'start_year', 'end_year', 'is_active']
    list_filter = ['is_active', 'subject', 'start_year']
    filter_horizontal = ['grades']

@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ['student_id', 'first_name', 'last_name', 'grade', 'enrollment_date', 'is_active']
    list_filter = ['grade', 'enrollment_date', 'is_active']
    search_fields = ['student_id', 'first_name', 'last_name']

@admin.register(StudentSubject)
class StudentSubjectAdmin(admin.ModelAdmin):
    list_display = ['student', 'subject', 'teacher', 'current_score']
    list_filter = ['subject', 'teacher']
    search_fields = ['student__first_name', 'student__last_name']

@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ['title', 'subject', 'teacher', 'grade', 'assessment_type', 'date_conducted']
    list_filter = ['assessment_type', 'subject', 'teacher', 'date_conducted']
    search_fields = ['title']

@admin.register(StudentAssessment)
class StudentAssessmentAdmin(admin.ModelAdmin):
    list_display = ['student', 'assessment', 'score', 'get_percentage', 'submitted_at']
    list_filter = ['assessment__subject', 'assessment__teacher']
    
    def get_percentage(self, obj):
        return f"{obj.get_percentage():.1f}%"
    get_percentage.short_description = 'Percentage'

@admin.register(AIRecommendation)
class AIRecommendationAdmin(admin.ModelAdmin):
    list_display = ['title', 'teacher', 'recommendation_type', 'priority', 'subject', 'confidence_score', 'is_implemented']
    list_filter = ['recommendation_type', 'priority', 'subject', 'is_implemented']
    search_fields = ['title', 'description']

@admin.register(RecommendationImplementation)
class RecommendationImplementationAdmin(admin.ModelAdmin):
    list_display = ['recommendation', 'effectiveness_rating', 'implemented_at']
    list_filter = ['effectiveness_rating', 'implemented_at']

@admin.register(ParentFeedback)
class ParentFeedbackAdmin(admin.ModelAdmin):
    list_display = ['student', 'teacher', 'subject', 'parent_name', 'feedback_type', 'rating', 'date_submitted']
    list_filter = ['feedback_type', 'rating', 'subject', 'teacher']
    search_fields = ['parent_name', 'student__first_name', 'student__last_name']

@admin.register(TopicDifficulty)
class TopicDifficultyAdmin(admin.ModelAdmin):
    list_display = ['topic_name', 'subject', 'difficulty_level', 'students_struggling_count', 'teacher']
    list_filter = ['subject', 'teacher']
    search_fields = ['topic_name']

@admin.register(TeacherInsight)
class TeacherInsightAdmin(admin.ModelAdmin):
    list_display = ['teacher', 'total_teaching_hours', 'students_impacted', 'avg_class_performance', 'best_performing_subject']
    list_filter = ['best_performing_subject']
