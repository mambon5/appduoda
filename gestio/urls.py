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
    path('classes/<int:pk>/editar/', views.editar_classe_view, name='editar_classe'),
    path('classes/<int:pk>/eliminar/', views.eliminar_classe_view, name='eliminar_classe'),
    path('alumnes/', views.llista_alumnes_view, name='llista_alumnes'),
    path('alumnes/<int:pk>/editar/', views.editar_alumne_view, name='editar_alumne'),
    path('pagament-pares/', views.pagament_pares_view, name='pagament_pares'),
    path('ingressos/', views.ingressos_view, name='ingressos'),
    path('ingressos/export/<str:fmt>/', views.ingressos_export_view, name='ingressos_export'),
    path('classes/', views.classes_llista_view, name='classes_llista'),
    path('classes/export/<str:fmt>/', views.classes_export_view, name='classes_export'),
    path('pagaments/<int:pk>/editar/', views.editar_pagament_view, name='editar_pagament'),
    path('pagaments/<int:pk>/eliminar/', views.eliminar_pagament_view, name='eliminar_pagament'),
    path('pagaments-professors/', views.pagaments_professors_view, name='pagaments_professors'),
    path('pagaments-professors/<int:pk>/editar/', views.editar_pagament_professor_view, name='editar_pagament_professor'),
    path('pagaments-professors/<int:pk>/eliminar/', views.eliminar_pagament_professor_view, name='eliminar_pagament_professor'),
    path('despeses/', views.despeses_negoci_view, name='despeses_negoci'),
    path('despeses/<int:pk>/editar/', views.editar_despesa_negoci_view, name='editar_despesa_negoci'),
    path('despeses/<int:pk>/eliminar/', views.eliminar_despesa_negoci_view, name='eliminar_despesa_negoci'),
    path('professors/<int:pk>/toggle-admin/', views.toggle_professor_admin_view, name='toggle_professor_admin'),
    path('professors/<int:pk>/editar/', views.editar_professor_view, name='editar_professor'),
    path('nivells/', views.nivells_educatius_view, name='nivells_educatius'),
    path('nivells/<int:pk>/editar/', views.editar_nivell_view, name='editar_nivell'),
    path('nivells/<int:pk>/eliminar/', views.eliminar_nivell_view, name='eliminar_nivell'),
    path('profes/', views.admin_profes_view, name='admin_profes'),
    path('profes/<int:pk>/editar/', views.editar_profe_view, name='editar_profe'),
    path('liquidacio/', views.liquidacio_view, name='liquidacio'),
    path('liquidacio/pdf/', views.liquidacio_pdf_view, name='liquidacio_pdf'),
    path('canvis/', views.registre_canvis_view, name='registre_canvis'),
    path('registro-alumne/', views.registro_alumne_view, name='registro_alumne'),
    path('verificar-email/', views.verify_email_view, name='verify_email'),
]
