from rest_framework import serializers
from django.contrib.auth.models import User
from .models import (
    Teacher, Subject, Grade, TeacherSubject, Student, StudentSubject,
    Assessment, StudentAssessment, AIRecommendation, RecommendationImplementation,
    ParentFeedback, TopicDifficulty, TeacherInsight
)

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']

class TeacherSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    
    class Meta:
        model = Teacher
        fields = '__all__'

class SubjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subject
        fields = '__all__'

class GradeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Grade
        fields = '__all__'

class TeacherSubjectSerializer(serializers.ModelSerializer):
    subject = SubjectSerializer(read_only=True)
    grades = GradeSerializer(many=True, read_only=True)
    
    class Meta:
        model = TeacherSubject
        fields = '__all__'

class StudentSerializer(serializers.ModelSerializer):
    grade = GradeSerializer(read_only=True)
    
    class Meta:
        model = Student
        fields = '__all__'

class StudentSubjectSerializer(serializers.ModelSerializer):
    student = StudentSerializer(read_only=True)
    subject = SubjectSerializer(read_only=True)
    
    class Meta:
        model = StudentSubject
        fields = '__all__'

class AssessmentSerializer(serializers.ModelSerializer):
    subject = SubjectSerializer(read_only=True)
    grade = GradeSerializer(read_only=True)
    
    class Meta:
        model = Assessment
        fields = '__all__'

class StudentAssessmentSerializer(serializers.ModelSerializer):
    student = StudentSerializer(read_only=True)
    assessment = AssessmentSerializer(read_only=True)
    percentage = serializers.SerializerMethodField()
    
    def get_percentage(self, obj):
        return obj.get_percentage()
    
    class Meta:
        model = StudentAssessment
        fields = '__all__'

class AIRecommendationSerializer(serializers.ModelSerializer):
    subject = SubjectSerializer(read_only=True)
    
    class Meta:
        model = AIRecommendation
        fields = '__all__'

class RecommendationImplementationSerializer(serializers.ModelSerializer):
    recommendation = AIRecommendationSerializer(read_only=True)
    
    class Meta:
        model = RecommendationImplementation
        fields = '__all__'

class ParentFeedbackSerializer(serializers.ModelSerializer):
    student = StudentSerializer(read_only=True)
    subject = SubjectSerializer(read_only=True)
    
    class Meta:
        model = ParentFeedback
        fields = '__all__'

class TopicDifficultySerializer(serializers.ModelSerializer):
    subject = SubjectSerializer(read_only=True)
    
    class Meta:
        model = TopicDifficulty
        fields = '__all__'

class TeacherInsightSerializer(serializers.ModelSerializer):
    class Meta:
        model = TeacherInsight
        fields = '__all__'

# Dashboard-specific serializers for combined data
class StudentWithAIInsightsSerializer(serializers.ModelSerializer):
    grade = GradeSerializer(read_only=True)
    subjects = serializers.SerializerMethodField()
    ai_insights = serializers.SerializerMethodField()
    overall_performance = serializers.SerializerMethodField()
    
    def get_subjects(self, obj):
        subjects_data = {}
        for subject_rel in obj.subjects.all():
            subjects_data[subject_rel.subject.name.lower()] = {
                'score': subject_rel.current_score,
                'trend': 'stable',  # This could be calculated based on recent assessments
                'struggles': []  # This could be derived from poor performance areas
            }
        return subjects_data
    
    def get_ai_insights(self, obj):
        # This would be calculated based on the student's performance data
        return {
            'strengths': ['Problem solving', 'Logical thinking'],
            'weaknesses': ['Essay structure', 'Time management'],
            'recommendations': ['Focus on writing practice', 'Provide essay templates'],
            'risk_level': 'low',
            'improvement_potential': 8
        }
    
    def get_overall_performance(self, obj):
        subjects = obj.subjects.all()
        if subjects:
            total_score = sum([s.current_score for s in subjects])
            return round(total_score / len(subjects), 1)
        return 0.0
    
    class Meta:
        model = Student
        fields = ['student_id', 'first_name', 'last_name', 'grade', 'subjects', 'ai_insights', 'overall_performance']

class DashboardStatsSerializer(serializers.Serializer):
    class_average = serializers.FloatField()
    top_performers = serializers.CharField()
    improvement_rate = serializers.CharField()
    ai_confidence = serializers.CharField()

class PerformanceTrendsSerializer(serializers.Serializer):
    month = serializers.CharField()
    mathematics = serializers.FloatField()
    history = serializers.FloatField()
    overall = serializers.FloatField()
