from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('registro/', views.registro_profe_view, name='registro_profe'),
    path('login/', views.RememberMeLoginView.as_view(), name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('password-reset/', auth_views.PasswordResetView.as_view(
        template_name='gestio/password_reset_form.html',
        email_template_name='gestio/password_reset_email.html',
        subject_template_name='gestio/password_reset_subject.txt',
    ), name='password_reset'),
    path('password-reset/done/', auth_views.PasswordResetDoneView.as_view(
        template_name='gestio/password_reset_done.html',
    ), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='gestio/password_reset_confirm.html',
    ), name='password_reset_confirm'),
    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(
        template_name='gestio/password_reset_complete.html',
    ), name='password_reset_complete'),
    path('dashboard/', views.dashboard_profe_view, name='dashboard_profe'),
    path('pagament-pares/', views.pagament_pares_view, name='pagament_pares'),
    path('liquidacio/', views.liquidacio_view, name='liquidacio'),
    path('registro-alumne/', views.registro_alumne_view, name='registro_alumne'),
    path('verificar-email/', views.verify_email_view, name='verify_email'),
]
