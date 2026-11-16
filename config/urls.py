from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import include, path
from django.http import JsonResponse
from django.db import connection
from dqtech_apps.accounts import mfa
from dqtech_apps.integrations.settings_views import ConfiguredPasswordResetForm


def ready(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
    except Exception:
        return JsonResponse({'status':'unavailable'},status=503)
    return JsonResponse({'status':'ready'})

urlpatterns = [path('health/', lambda request: JsonResponse({'status': 'ok'})),
               path('accounts/mfa/verify/',mfa.verify,name='mfa_verify'),
               path('accounts/mfa/setup/',mfa.setup,name='mfa_setup'),
               path('accounts/mfa/disable/',mfa.disable,name='mfa_disable'),
               path('ready/',ready),
               path('accounts/password-reset/',auth.PasswordResetView.as_view(template_name='registration/account_form.html',
                    form_class=ConfiguredPasswordResetForm,
                    email_template_name='registration/reset_email.txt',subject_template_name='registration/reset_subject.txt',
                    extra_context={'title':'Reset your password'}),name='password_reset'),
               path('accounts/password-reset/done/',auth.PasswordResetDoneView.as_view(template_name='registration/account_done.html',
                    extra_context={'title':'Check your email','detail':'If an active account matches that address, a password reset link has been sent.'}),name='password_reset_done'),
               path('accounts/reset/<uidb64>/<token>/',auth.PasswordResetConfirmView.as_view(template_name='registration/account_form.html',
                    extra_context={'title':'Choose a new password'}),name='password_reset_confirm'),
               path('accounts/reset/complete/',auth.PasswordResetCompleteView.as_view(template_name='registration/account_done.html',
                    extra_context={'title':'Password reset complete','detail':'You can now sign in with your new password.'}),name='password_reset_complete'),
               path('accounts/password-change/',auth.PasswordChangeView.as_view(template_name='registration/account_form.html',
                    extra_context={'title':'Change your password'}),name='password_change'),
               path('accounts/password-change/done/',auth.PasswordChangeDoneView.as_view(template_name='registration/account_done.html',
                    extra_context={'title':'Password changed','detail':'Your password has been updated.'}),name='password_change_done'),
               path('admin/', admin.site.urls),
               path('accounts/login/', auth.LoginView.as_view(template_name='registration/login.html'), name='login'),
               path('accounts/logout/', auth.LogoutView.as_view(), name='logout'),
               path('', include('workspace.urls'))]
