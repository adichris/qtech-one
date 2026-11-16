from datetime import timedelta
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST
from dqtech_apps.organisations.access import workspace_required
from dqtech_apps.organisations.access import require_manager
from dqtech_apps.academy.models import Course
from dqtech_apps.academy.models import Enrollment
from django.http import Http404
from django.urls import reverse
from dqtech_apps.academy.models import Lesson
from dqtech_apps.academy.models import LessonCompletion
from dqtech_apps.academy.models import Question
from dqtech_apps.academy.models import QuizAttempt
from dqtech_apps.academy.models import Certificate
from dqtech_apps.notifications.models import Notification
from dqtech_apps.academy.forms import LessonForm
from dqtech_apps.academy.forms import QuestionForm
from dqtech_apps.core.actions import audit
from dqtech_apps.core.actions import manager
from dqtech_apps.core.actions import form_page
from .permissions import can_teach,require_teacher
from .models import CourseResource
from .forms import ResourceForm
from dqtech_apps.files.forms import UploadForm
from django.core import signing


@workspace_required
def academy(request):
    qs = Course.objects.for_org(request.organisation).filter(archived=False).order_by('start_date')
    if request.membership.role not in ('owner', 'manager'):
        qs = qs.filter(Q(published=True)|Q(lead_instructor=request.user)) if request.membership.role=='staff' else qs.filter(published=True)
    if request.GET.get('q'):
        qs = qs.filter(Q(title__icontains=request.GET['q']) | Q(category__icontains=request.GET['q']))
    enrolled = set(Enrollment.objects.for_org(request.organisation).filter(user=request.user).values_list('course_id', flat=True))
    return render(request, 'workspace/academy.html', {'active': 'academy', 'title': 'Build your next advantage.', 'courses': qs[:100], 'enrolled': enrolled})


@workspace_required
@require_POST
def enroll(request, pk):
    with transaction.atomic():
        obj = get_object_or_404(Course.objects.for_org(request.organisation).select_for_update(), pk=pk, published=True, archived=False)
        if Enrollment.objects.filter(course=obj, user=request.user).exists():
            messages.info(request, 'You are already enrolled.')
        elif obj.enrollments.count() >= obj.capacity:
            messages.error(request, 'This course is full.')
        else:
            Enrollment.objects.create(organisation=request.organisation, course=obj, user=request.user)
            audit(request, 'Enrolled in a course', obj)
            messages.success(request, f'You are enrolled in {obj.title}.')
    return redirect('academy')


def course_for(request, pk):
    qs = Course.objects.for_org(request.organisation)
    obj=get_object_or_404(qs,pk=pk)
    if not can_teach(request,obj) and (not obj.published or obj.archived):
        raise Http404
    return obj


def require_enrolled(request, course):
    if not can_teach(request,course) and not Enrollment.objects.for_org(request.organisation).filter(course=course, user=request.user).exists():
        raise PermissionDenied('Enrol in this course to access its lessons.')


def update_progress(request, course):
    lesson_ids = course.lessons.filter(published=True).values_list('pk', flat=True)
    total = len(lesson_ids)
    done = LessonCompletion.objects.for_org(request.organisation).filter(user=request.user, lesson_id__in=lesson_ids).count()
    Enrollment.objects.for_org(request.organisation).filter(course=course, user=request.user).update(progress=round(done * 100 / total) if total else 0)
    if total and done == total and course.questions.exists() and QuizAttempt.objects.for_org(request.organisation).filter(course=course, user=request.user, passed=True).exists():
        cert, created = Certificate.objects.get_or_create(organisation=request.organisation, course=course, user=request.user,
            defaults={'recipient_name': request.user.get_full_name() or request.user.username, 'course_title': course.title})
        if created:
            audit(request, 'Earned course completion certificate', cert)
            Notification.objects.create(organisation=request.organisation, user=request.user, title=f'Certificate earned: {course.title}'[:200], url=reverse('certificate',args=[cert.pk]))


@workspace_required
def course_detail(request, pk):
    course = course_for(request, pk)
    lessons = course.lessons.all() if can_teach(request,course) else course.lessons.filter(published=True)
    enrollment = Enrollment.objects.for_org(request.organisation).filter(course=course, user=request.user).first()
    completed = set(LessonCompletion.objects.for_org(request.organisation).filter(user=request.user, lesson__course=course).values_list('lesson_id', flat=True))
    return render(request, 'workspace/course_detail.html', {'title': course.title, 'active':'academy', 'course': course,
        'lessons': lessons, 'completed': completed, 'enrollment': enrollment,
        'certificate': Certificate.objects.for_org(request.organisation).filter(course=course, user=request.user).first(),
        'attempts': QuizAttempt.objects.for_org(request.organisation).filter(course=course, user=request.user).order_by('-created_at')[:5],
        'questions': course.questions.all() if can_teach(request,course) else [], 'can_learn': bool(enrollment) or can_teach(request,course),
        'can_teach':can_teach(request,course),'resources':course.resources.all() if can_teach(request,course) else course.resources.filter(published=True),
        'upload_form':UploadForm()})


@workspace_required
def lesson_detail(request, pk):
    lesson = get_object_or_404(Lesson.objects.for_org(request.organisation).select_related('course'), pk=pk)
    course_for(request, lesson.course_id)
    require_enrolled(request, lesson.course)
    if not lesson.published and not can_teach(request,lesson.course):
        raise Http404
    if request.method == 'POST':
        if not Enrollment.objects.for_org(request.organisation).filter(course=lesson.course,user=request.user).exists():
            raise PermissionDenied('Enrol before recording lesson completion.')
        with transaction.atomic():
            # Serialize progress updates for a learner on their enrolment.
            Enrollment.objects.select_for_update().get(course=lesson.course,user=request.user)
            completion, created = LessonCompletion.objects.get_or_create(organisation=request.organisation, lesson=lesson, user=request.user)
            if created:
                audit(request, 'Completed lesson', lesson)
            update_progress(request, lesson.course)
        messages.success(request, 'Lesson completion recorded.')
        return redirect('course_detail',pk=lesson.course_id)
    return render(request,'workspace/lesson.html',{'title':lesson.title,'active':'academy','lesson':lesson,
        'completed':LessonCompletion.objects.filter(lesson=lesson,user=request.user).exists()})


@workspace_required
def course_content(request, pk, kind, item=None):
    if kind not in ('lesson','question'):
        raise Http404
    course = course_for(request,pk)
    require_teacher(request,course)
    form_class, model = (LessonForm, Lesson) if kind == 'lesson' else (QuestionForm, Question)
    instance = get_object_or_404(model.objects.for_org(request.organisation),pk=item,course=course) if item else model(organisation=request.organisation,course=course)
    form = form_class(request.POST or None,instance=instance)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            obj=form.save()
            audit(request,f'Saved course {kind}',obj)
        return redirect('course_detail',pk=course.pk)
    return form_page(request,form,f'{"Edit" if item else "Add"} {kind}',reverse('course_detail',args=[pk]),'academy')


@workspace_required
def quiz(request, pk):
    course=course_for(request,pk)
    require_enrolled(request,course)
    enrollment=get_object_or_404(Enrollment.objects.for_org(request.organisation),course=course,user=request.user)
    questions=course.questions.order_by('created_at')
    if not questions.exists():
        messages.info(request,'The assessment has not been published yet.')
        return redirect('course_detail',pk=pk)
    if request.method == 'POST':
        with transaction.atomic():
            Enrollment.objects.select_for_update().get(pk=enrollment.pk)
            if QuizAttempt.objects.filter(course=course,user=request.user,created_at__gte=timezone.now()-timedelta(hours=1)).count() >= 10:
                return HttpResponse('Assessment attempt limit reached. Try again in an hour.',status=429)
            if any(request.POST.get(str(q.pk)) not in ('a','b','c') for q in questions):
                messages.error(request,'Answer every question before submitting.')
            else:
                correct=sum(request.POST.get(str(q.pk))==q.correct_answer for q in questions)
                score=correct * 100 // questions.count()
                attempt=QuizAttempt.objects.create(organisation=request.organisation,course=course,user=request.user,score=score,passed=score>=70)
                update_progress(request,course)
                audit(request,'Submitted course assessment',attempt)
                messages.success(request,f'Assessment result: {score}%. '+('Passed.' if score>=70 else 'Review the lessons and try again.'))
                return redirect('course_detail',pk=pk)
    return render(request,'workspace/quiz.html',{'title':f'{course.title} · Assessment','active':'academy','course':course,'questions':questions})


@workspace_required
def certificate(request, pk):
    qs=Certificate.objects.for_org(request.organisation)
    if not manager(request):
        qs=qs.filter(Q(user=request.user)|Q(course__lead_instructor=request.user)) if request.membership.role=='staff' else qs.filter(user=request.user)
    cert=get_object_or_404(qs,pk=pk)
    token=signing.dumps(str(cert.pk),salt='dqtech.certificate')
    return render(request,'workspace/certificate.html',{'cert':cert,'title':'Certificate of completion',
        'verification_url':request.build_absolute_uri(reverse('certificate_verify',args=[token]))})


@workspace_required
def course_resource(request,pk,item=None):
    course=course_for(request,pk)
    require_teacher(request,course)
    obj=get_object_or_404(CourseResource.objects.for_org(request.organisation),course=course,pk=item) if item else CourseResource(organisation=request.organisation,course=course)
    form=ResourceForm(request.POST or None,instance=obj)
    if request.method=='POST' and form.is_valid():
        with transaction.atomic():
            resource=form.save()
            audit(request,'Saved academy resource',resource)
        return redirect('course_detail',pk=pk)
    return form_page(request,form,'Learning resource',reverse('course_detail',args=[pk]),'academy')


@workspace_required
def learner_report(request,pk):
    course=course_for(request,pk)
    require_teacher(request,course)
    rows=[]
    lessons=list(course.lessons.filter(published=True).values_list('pk',flat=True))
    for enrollment in course.enrollments.select_related('user').order_by('user__username'):
        done=LessonCompletion.objects.for_org(request.organisation).filter(user=enrollment.user,lesson_id__in=lessons).count()
        attempts=QuizAttempt.objects.for_org(request.organisation).filter(course=course,user=enrollment.user)
        best=attempts.order_by('-score').first()
        cert=Certificate.objects.for_org(request.organisation).filter(course=course,user=enrollment.user).first()
        rows.append({'learner':enrollment.user,'completed':done,'total':len(lessons),'progress':round(done*100/len(lessons)) if lessons else 0,
                     'best_score':best.score if best else None,'attempt_count':attempts.count(),'certificate':cert})
    return render(request,'academy/learner_report.html',{'title':f'Learners · {course.title}','active':'academy','course':course,'rows':rows})


@workspace_required
@require_POST
def certificate_revoke(request,pk):
    require_manager(request)
    cert=get_object_or_404(Certificate.objects.for_org(request.organisation),pk=pk)
    with transaction.atomic():
        cert.revoked=True
        cert.save(update_fields=['revoked','updated_at'])
        audit(request,'Revoked academy certificate',cert)
    return redirect('learner_report',pk=cert.course_id)


def certificate_verify(request,token):
    try:
        pk=signing.loads(token,salt='dqtech.certificate')
    except signing.BadSignature:
        return render(request,'academy/verify.html',{'invalid':True},status=400)
    cert=get_object_or_404(Certificate.objects.select_related('organisation'),pk=pk)
    response=render(request,'academy/verify.html',{'cert':cert})
    response['Cache-Control']='no-store'
    response['X-Robots-Tag']='noindex, nofollow'
    return response
