from django.db import models
from django.contrib.auth.models import User

class Teacher(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    teacher_id = models.CharField(max_length=20, unique=True)
    phone = models.CharField(max_length=20)
    address = models.TextField()
    experience = models.CharField(max_length=20)
    join_date = models.DateField()
    qualification = models.TextField()
    department = models.CharField(max_length=100)
    profile_image = models.ImageField(upload_to='teacher_profiles/', null=True, blank=True)
    
    def __str__(self):
        return f"{self.user.first_name} {self.user.last_name} ({self.teacher_id})"

class Subject(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    
    def __str__(self):
        return self.name

class Grade(models.Model):
    CLASS_CHOICES = [
        ('11', 'Class 11'),
        ('12', 'Class 12'),
    ]
    
    SECTION_CHOICES = [
        ('A', 'A'),
        ('B', 'B'),
        ('C', 'C'),
        ('D', 'D'),
    ]
    
    class_number = models.CharField(max_length=2, choices=CLASS_CHOICES)
    section = models.CharField(max_length=1, choices=SECTION_CHOICES, default='A')
    description = models.TextField(blank=True)
    
    class Meta:
        unique_together = ['class_number', 'section']
    
    def __str__(self):
        return f"Class {self.class_number}{self.section}"

class TeacherSubject(models.Model):
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name='subjects_taught')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    grades = models.ManyToManyField(Grade)
    start_year = models.IntegerField()
    end_year = models.IntegerField(null=True, blank=True)  # Null if currently teaching
    is_active = models.BooleanField(default=True)
    
    class Meta:
        unique_together = ['teacher', 'subject']
    
    def __str__(self):
        return f"{self.teacher.user.first_name} - {self.subject.name}"

class Student(models.Model):
    student_id = models.CharField(max_length=20, unique=True)
    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50)
    grade = models.ForeignKey(Grade, on_delete=models.CASCADE)
    email = models.EmailField(blank=True)
    enrollment_date = models.DateField()
    is_active = models.BooleanField(default=True)
    
    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.student_id})"

class StudentSubject(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='subjects')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE)
    current_score = models.FloatField(default=0.0)
    
    class Meta:
        unique_together = ['student', 'subject']
    
    def __str__(self):
        return f"{self.student.first_name} - {self.subject.name}"

class Assessment(models.Model):
    ASSESSMENT_TYPES = [
        ('test', 'Test'),
        ('quiz', 'Quiz'),
        ('assignment', 'Assignment'),
        ('exam', 'Exam'),
    ]
    
    title = models.CharField(max_length=200)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE)
    grade = models.ForeignKey(Grade, on_delete=models.CASCADE)
    assessment_type = models.CharField(max_length=20, choices=ASSESSMENT_TYPES)
    date_created = models.DateTimeField(auto_now_add=True)
    date_conducted = models.DateField()
    max_score = models.FloatField()
    duration_minutes = models.IntegerField()
    
    def __str__(self):
        return f"{self.title} - {self.subject.name}"

class StudentAssessment(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE)
    score = models.FloatField()
    submitted_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['student', 'assessment']
    
    def get_percentage(self):
        return (self.score / self.assessment.max_score) * 100
    
    def __str__(self):
        return f"{self.student.first_name} - {self.assessment.title}: {self.score}"

class AIRecommendation(models.Model):
    RECOMMENDATION_TYPES = [
        ('improvement', 'Improvement'),
        ('success', 'Success'),
        ('suggestion', 'Suggestion'),
        ('alert', 'Alert'),
    ]
    
    PRIORITY_LEVELS = [
        ('high', 'High'),
        ('medium', 'Medium'),
        ('low', 'Low'),
    ]
    
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    description = models.TextField()
    recommendation_type = models.CharField(max_length=20, choices=RECOMMENDATION_TYPES)
    priority = models.CharField(max_length=10, choices=PRIORITY_LEVELS)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    affected_students_count = models.IntegerField()
    confidence_score = models.FloatField()
    impact_level = models.CharField(max_length=20)
    created_at = models.DateTimeField(auto_now_add=True)
    is_implemented = models.BooleanField(default=False)
    
    def __str__(self):
        return f"{self.title} - {self.teacher.user.first_name}"

class RecommendationImplementation(models.Model):
    recommendation = models.OneToOneField(AIRecommendation, on_delete=models.CASCADE)
    actions_taken = models.TextField()
    timeline = models.CharField(max_length=100)
    students_impacted = models.CharField(max_length=200)
    results_observed = models.TextField()
    effectiveness_rating = models.CharField(max_length=20)
    challenges_faced = models.TextField(blank=True)
    next_steps = models.TextField(blank=True)
    implemented_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Implementation: {self.recommendation.title}"

class ParentFeedback(models.Model):
    FEEDBACK_TYPES = [
        ('positive', 'Positive'),
        ('negative', 'Negative'),
        ('neutral', 'Neutral'),
    ]
    
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    parent_name = models.CharField(max_length=100)
    feedback_type = models.CharField(max_length=10, choices=FEEDBACK_TYPES)
    feedback_text = models.TextField()
    rating = models.IntegerField(choices=[(i, i) for i in range(1, 6)])  # 1-5 rating
    date_submitted = models.DateTimeField(auto_now_add=True)
    teacher_response = models.TextField(blank=True)
    response_date = models.DateTimeField(null=True, blank=True)
    
    def __str__(self):
        return f"Feedback from {self.parent_name} about {self.student.first_name}"

class TopicDifficulty(models.Model):
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    topic_name = models.CharField(max_length=100)
    difficulty_level = models.FloatField()  # Percentage 0-100
    students_struggling_count = models.IntegerField()
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE)
    
    def __str__(self):
        return f"{self.topic_name} - {self.difficulty_level}% difficulty"

class TeacherInsight(models.Model):
    teacher = models.OneToOneField(Teacher, on_delete=models.CASCADE)
    total_teaching_hours = models.IntegerField(default=0)
    students_impacted = models.IntegerField(default=0)
    avg_class_performance = models.FloatField(default=0.0)
    best_performing_subject = models.CharField(max_length=100, blank=True)
    monthly_goals_completed = models.IntegerField(default=0)
    monthly_goals_total = models.IntegerField(default=10)
    
    def __str__(self):
        return f"Insights for {self.teacher.user.first_name}"
