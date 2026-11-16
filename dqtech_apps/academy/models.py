from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from django.core.validators import MaxValueValidator
from dqtech_apps.core.models import TenantRecord


class Course(TenantRecord):
    title = models.CharField(max_length=180)
    category = models.CharField(max_length=60)
    summary = models.TextField()
    instructor = models.CharField(max_length=120)
    duration = models.CharField(max_length=60)
    start_date = models.DateField()
    capacity = models.PositiveIntegerField(default=25, validators=[MinValueValidator(1)])
    published = models.BooleanField(default=True)
    archived = models.BooleanField(default=False)
    public = models.BooleanField('Show on public website', default=False, db_default=False, help_text='Lists this item on the public DQTECH website.')
    lead_instructor=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL,related_name='teaching_courses')

    def __str__(self):
        return self.title

    class Meta:
        db_table = "workspace_course"


class Enrollment(TenantRecord):
    course = models.ForeignKey('academy.Course', on_delete=models.CASCADE, related_name='enrollments')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    progress = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(100)])

    class Meta:
        db_table = "workspace_enrollment"
        constraints = [models.UniqueConstraint(fields=['course', 'user'], name='unique_enrollment')]


class Lesson(TenantRecord):
    course = models.ForeignKey('academy.Course', on_delete=models.CASCADE, related_name='lessons')
    title = models.CharField(max_length=180)
    body = models.TextField()
    resource_url = models.URLField(blank=True)
    position = models.PositiveIntegerField(default=1)
    published = models.BooleanField(default=True)

    class Meta:
        db_table = "workspace_lesson"
        ordering = ['position', 'created_at']


class LessonCompletion(TenantRecord):
    lesson = models.ForeignKey('academy.Lesson', on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        db_table = "workspace_lessoncompletion"
        constraints = [models.UniqueConstraint(fields=['lesson', 'user'], name='unique_lesson_completion')]


class Question(TenantRecord):
    course = models.ForeignKey('academy.Course', on_delete=models.CASCADE, related_name='questions')
    prompt = models.CharField(max_length=500)
    option_a = models.CharField(max_length=300)
    option_b = models.CharField(max_length=300)
    option_c = models.CharField(max_length=300)
    correct_answer = models.CharField(max_length=1, choices=[('a', 'A'), ('b', 'B'), ('c', 'C')])

    class Meta:
        db_table = "workspace_question"


class QuizAttempt(TenantRecord):
    course = models.ForeignKey('academy.Course', on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    score = models.PositiveSmallIntegerField()
    passed = models.BooleanField(default=False)

    class Meta:
        db_table = "workspace_quizattempt"


class Certificate(TenantRecord):
    course = models.ForeignKey('academy.Course', on_delete=models.PROTECT)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    recipient_name = models.CharField(max_length=180)
    course_title = models.CharField(max_length=180)
    revoked=models.BooleanField(default=False)

    class Meta:
        db_table = "workspace_certificate"
        constraints = [models.UniqueConstraint(fields=['course', 'user'], name='unique_course_certificate')]


class CourseResource(TenantRecord):
    course=models.ForeignKey(Course,on_delete=models.CASCADE,related_name='resources')
    title=models.CharField(max_length=180)
    url=models.URLField()
    description=models.TextField(blank=True)
    published=models.BooleanField(default=True)

