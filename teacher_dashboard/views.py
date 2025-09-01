from rest_framework import viewsets, status
from rest_framework.decorators import api_view, action
from rest_framework.response import Response
from django.db.models import Avg, Count
from django.utils import timezone
from datetime import datetime, timedelta
from django.db import transaction, IntegrityError

from .models import (
    Teacher, Subject, Grade, TeacherSubject, Student, StudentSubject,
    Assessment, StudentAssessment, AIRecommendation, RecommendationImplementation,
    ParentFeedback, TopicDifficulty, TeacherInsight
)
from .serializers import (
    TeacherSerializer, SubjectSerializer, GradeSerializer, TeacherSubjectSerializer,
    StudentSerializer, StudentSubjectSerializer, AssessmentSerializer,
    StudentAssessmentSerializer, AIRecommendationSerializer,
    RecommendationImplementationSerializer, ParentFeedbackSerializer,
    TopicDifficultySerializer, TeacherInsightSerializer,
    StudentWithAIInsightsSerializer, DashboardStatsSerializer,
    PerformanceTrendsSerializer
)

class TeacherViewSet(viewsets.ModelViewSet):
    queryset = Teacher.objects.all()
    serializer_class = TeacherSerializer

class SubjectViewSet(viewsets.ModelViewSet):
    queryset = Subject.objects.all()
    serializer_class = SubjectSerializer

class StudentViewSet(viewsets.ModelViewSet):
    queryset = Student.objects.all()
    serializer_class = StudentSerializer

class AIRecommendationViewSet(viewsets.ModelViewSet):
    queryset = AIRecommendation.objects.all()
    serializer_class = AIRecommendationSerializer

    @action(detail=True, methods=['post'])
    def implement(self, request, pk=None):
        try:
            recommendation = self.get_object()
            implementation_data = request.data

            with transaction.atomic():
                implementation = RecommendationImplementation.objects.create(
                    recommendation=recommendation,
                    **implementation_data
                )

                recommendation.is_implemented = True
                recommendation.save()

            serializer = RecommendationImplementationSerializer(implementation)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        except AIRecommendation.DoesNotExist:
            return Response({'error': 'Recommendation not found.'}, status=status.HTTP_404_NOT_FOUND)
        except IntegrityError:
            return Response({'error': 'Database integrity error. Check provided data.'}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({'error': f'An unexpected error occurred: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class ParentFeedbackViewSet(viewsets.ModelViewSet):
    queryset = ParentFeedback.objects.all()
    serializer_class = ParentFeedbackSerializer

    @action(detail=True, methods=['post'])
    def respond(self, request, pk=None):
        try:
            feedback = self.get_object()
            response_text = request.data.get('response', '')

            if not response_text:
                return Response({'error': 'Response text cannot be empty.'}, status=status.HTTP_400_BAD_REQUEST)

            feedback.teacher_response = response_text
            feedback.response_date = timezone.now()
            feedback.save()

            serializer = self.get_serializer(feedback)
            return Response(serializer.data)
        except ParentFeedback.DoesNotExist:
            return Response({'error': 'Feedback not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': f'An unexpected error occurred: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
def get_all_teachers(request):
    """Get list of all teachers for selection"""
    try:
        print("Fetching all teachers...")
        teachers = Teacher.objects.all().select_related('user')
        serializer = TeacherSerializer(teachers, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    except Exception as e:
        print(f"Error fetching all teachers: {e}")
        return Response({'error': f'Could not retrieve teachers: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
def dashboard_stats(request):
    """Get dashboard statistics for the teacher"""
    teacher_id = request.GET.get('teacher_id', 'TCH001')
    try:
        teacher = Teacher.objects.get(teacher_id=teacher_id)

        # Calculate statistics
        all_students = Student.objects.filter(subjects__teacher=teacher).distinct()
        total_students = all_students.count()

        avg_performance = StudentSubject.objects.filter(teacher=teacher).aggregate(
            avg_score=Avg('current_score')
        )['avg_score'] or 0

        top_performers = StudentSubject.objects.filter(
            teacher=teacher,
            current_score__gte=90
        ).count()

        improvement_rate = 78  # This would be calculated based on historical data; keep as is for now

        stats = {
            'class_average': round(avg_performance, 1),
            'top_performers': f"{top_performers}/{total_students}",
            'improvement_rate': f"{improvement_rate}%",
            'ai_confidence': "94%"
        }

        serializer = DashboardStatsSerializer(stats)
        return Response(serializer.data, status=status.HTTP_200_OK)

    except Teacher.DoesNotExist:
        return Response({'error': 'Teacher not found.'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'error': f'An unexpected error occurred while fetching dashboard stats: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
def teacher_profile(request):
    """Get teacher profile with insights"""
    teacher_id = request.GET.get('teacher_id', 'TCH001')
    try:
        teacher = Teacher.objects.get(teacher_id=teacher_id)
        teacher_data = TeacherSerializer(teacher).data

        # Get teacher insights
        try:
            insights = TeacherInsight.objects.get(teacher=teacher)
            insights_data = TeacherInsightSerializer(insights).data
        except TeacherInsight.DoesNotExist:
            insights_data = { # Default/sample insights if not found
                'total_teaching_hours': 1247,
                'students_impacted': 247,
                'avg_class_performance': 87.4,
                'best_performing_subject': 'History'
            }
        except Exception as e:
            # Log this unexpected error but proceed with default insights
            print(f"Warning: Error fetching TeacherInsight for {teacher_id}: {e}")
            insights_data = {
                'total_teaching_hours': 1247,
                'students_impacted': 247,
                'avg_class_performance': 87.4,
                'best_performing_subject': 'History'
            }

        return Response({
            'teacher': teacher_data,
            'insights': insights_data
        }, status=status.HTTP_200_OK)

    except Teacher.DoesNotExist:
        return Response({'error': 'Teacher not found.'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'error': f'An unexpected error occurred while fetching teacher profile: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
def teacher_subjects(request):
    """Get subjects taught by teacher"""
    teacher_id = request.GET.get('teacher_id', 'TCH001')
    try:
        teacher = Teacher.objects.get(teacher_id=teacher_id)
        subjects_taught = TeacherSubject.objects.filter(teacher=teacher).select_related('subject').prefetch_related('grades')

        subjects_data = []
        for ts in subjects_taught:
            try:
                student_count = StudentSubject.objects.filter(
                    teacher=teacher,
                    subject=ts.subject
                ).count()

                avg_score = StudentSubject.objects.filter(
                    teacher=teacher,
                    subject=ts.subject
                ).aggregate(avg=Avg('current_score'))['avg'] or 0

                tests_this_month = Assessment.objects.filter(
                    teacher=teacher,
                    subject=ts.subject,
                    date_conducted__month=timezone.now().month,
                    date_conducted__year=timezone.now().year # Added year filter for accuracy
                ).count()

                grades_list = [grade.name for grade in ts.grades.all()]

                subject_info = {
                    'subject': ts.subject.name,
                    'grades': grades_list,
                    'years': f"{ts.start_year} - {'Present' if ts.is_active else ts.end_year}",
                    'students': student_count,
                    'status': 'Current' if ts.is_active else 'Previous',
                    'avg_score': round(avg_score, 1),
                    'improvement': '+5.2%',  # This would be calculated from historical data
                    'tests_this_month': tests_this_month
                }
                subjects_data.append(subject_info)
            except Exception as e:
                print(f"Warning: Error processing subject {ts.subject.name} for teacher {teacher_id}: {e}")
                # Decide if you want to skip this subject or include partial data
                # For now, it will just log and continue to the next subject

        return Response(subjects_data, status=status.HTTP_200_OK)

    except Teacher.DoesNotExist:
        return Response({'error': 'Teacher not found.'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'error': f'An unexpected error occurred while fetching teacher subjects: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
def students_with_ai_insights(request):
    """Get students with AI insights for the teacher"""
    teacher_id = request.GET.get('teacher_id', 'TCH001')
    try:
        teacher = Teacher.objects.get(teacher_id=teacher_id)
        students = Student.objects.filter(subjects__teacher=teacher).distinct().prefetch_related('subjects__subject')

        serializer = StudentWithAIInsightsSerializer(students, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    except Teacher.DoesNotExist:
        return Response({'error': 'Teacher not found.'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'error': f'An unexpected error occurred while fetching students with AI insights: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
def performance_trends(request):
    """Get performance trends over months"""
    try:
        # This would typically calculate from actual assessment data
        # For now, returning sample data structure
        trends_data = [
            {'month': 'Jan', 'mathematics': 82, 'history': 79, 'overall': 80.5},
            {'month': 'Feb', 'mathematics': 84, 'history': 81, 'overall': 82.5},
            {'month': 'Mar', 'mathematics': 86, 'history': 83, 'overall': 84.5},
            {'month': 'Apr', 'mathematics': 85, 'history': 85, 'overall': 85},
            {'month': 'May', 'mathematics': 87, 'history': 86, 'overall': 86.5},
            {'month': 'Jun', 'mathematics': 88, 'history': 87, 'overall': 87.5},
            {'month': 'Jul', 'mathematics': 89, 'history': 88, 'overall': 88.5},
            {'month': 'Aug', 'mathematics': 87, 'history': 89, 'overall': 88},
        ]
        return Response(trends_data, status=status.HTTP_200_OK)
    except Exception as e:
        return Response({'error': f'An unexpected error occurred while fetching performance trends: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def ai_recommendations(request):
    """Get AI recommendations for the teacher"""
    teacher_id = request.GET.get('teacher_id', 'TCH001')
    try:
        teacher = Teacher.objects.get(teacher_id=teacher_id)
        recommendations = AIRecommendation.objects.filter(teacher=teacher).order_by('-created_at')

        serializer = AIRecommendationSerializer(recommendations, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    except Teacher.DoesNotExist:
        return Response({'error': 'Teacher not found.'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'error': f'An unexpected error occurred while fetching AI recommendations: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
def parent_feedback_list(request):
    """Get parent feedback for the teacher"""
    teacher_id = request.GET.get('teacher_id', 'TCH001')
    try:
        teacher = Teacher.objects.get(teacher_id=teacher_id)
        feedback = ParentFeedback.objects.filter(teacher=teacher).order_by('-date_submitted')

        serializer = ParentFeedbackSerializer(feedback, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    except Teacher.DoesNotExist:
        return Response({'error': 'Teacher not found.'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'error': f'An unexpected error occurred while fetching parent feedback: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
def topic_difficulties(request):
    """Get topic difficulties analysis"""
    teacher_id = request.GET.get('teacher_id', 'TCH001')
    try:
        teacher = Teacher.objects.get(teacher_id=teacher_id)
        difficulties = TopicDifficulty.objects.filter(teacher=teacher)

        serializer = TopicDifficultySerializer(difficulties, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    except Teacher.DoesNotExist:
        return Response({'error': 'Teacher not found.'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'error': f'An unexpected error occurred while fetching topic difficulties: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
def monthly_test_stats(request):
    """Get monthly test statistics"""
    teacher_id = request.GET.get('teacher_id', 'TCH001')
    try:
        teacher = Teacher.objects.get(teacher_id=teacher_id)

        # Calculate monthly test statistics
        monthly_stats = []
        current_year = timezone.now().year # Use current year
        for month_num in range(1, 13):  # Iterate through all 12 months
            # Check if this month is in the past or current month
            if month_num > timezone.now().month and current_year == timezone.now().year:
                break # Stop if we are in future months of the current year

            tests_count = Assessment.objects.filter(
                teacher=teacher,
                date_conducted__month=month_num,
                date_conducted__year=current_year
            ).count()

            avg_score = StudentAssessment.objects.filter(
                assessment__teacher=teacher,
                assessment__date_conducted__month=month_num,
                assessment__date_conducted__year=current_year
            ).aggregate(avg=Avg('score'))['avg']

            month_name = datetime(current_year, month_num, 1).strftime('%b') # Get short month name

            monthly_stats.append({
                'month': month_name,
                'tests': tests_count,
                'avgScore': round(avg_score, 1) if avg_score is not None else 0.0 # Default to 0.0 if no tests
            })

        return Response(monthly_stats, status=status.HTTP_200_OK)

    except Teacher.DoesNotExist:
        return Response({'error': 'Teacher not found.'}, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({'error': f'An unexpected error occurred while fetching monthly test stats: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)