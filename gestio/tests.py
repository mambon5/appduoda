from django.test import TestCase, override_settings
from django.conf import settings
from django.core import mail
from django.urls import reverse
from django.contrib.auth.models import User
from django.core.management import call_command
from decimal import Decimal
import datetime
import os
import re
from gestio.models import (
    NivellEducatiu, TarifaProfessor, Materia, Alumne, Professor, Classe, PagamentAlumne, PagamentProfessor,
    DespesaNegoci, RegistreCanvi
)
from gestio.forms import (
    ClasseForm, PagamentAlumneForm, ProfessorRegistrationForm,
    AlumneRegistrationForm, PagamentProfessorForm, DespesaNegociForm
)

class ModelAndBusinessLogicTests(TestCase):
    def setUp(self):
        # Matèries
        self.mat_mates = Materia.objects.create(nom="Matemàtiques")
        self.mat_angles = Materia.objects.create(nom="Anglès")

        # Alumnes
        self.alumne1 = Alumne.objects.create(
            nom="Marc",
            cognoms="Soler",
            curs="ESO",
            nom_pare="Joan Soler",
            telefon_pare="600111222",
            preu_per_hora=Decimal('15.00')
        )
        self.alumne1.materies.add(self.mat_mates)

        self.alumne2 = Alumne.objects.create(
            nom="Laia",
            cognoms="Soler",
            curs="1BATX",
            nom_pare="Joan Soler",
            telefon_pare="600111222",
            preu_per_hora=Decimal('18.00')
        )
        self.alumne2.materies.add(self.mat_mates, self.mat_angles)

        # Professor amb preus per defecte (12, 16, 21, 25, 25)
        self.user_prof = User.objects.create_user(username="prof_anna", password="password123")
        self.professor = Professor.objects.create(
            user=self.user_prof,
            nom="Anna",
            cognoms="Vidal",
            email="anna@example.com",
            preu_1_alumne=Decimal('12.00'),
            preu_2_alumnes=Decimal('16.00'),
            preu_3_alumnes=Decimal('21.00'),
            preu_4_alumnes=Decimal('25.00'),
            preu_5_mes_alumnes=Decimal('25.00')
        )
        self.professor.materies.add(self.mat_mates)

    def test_materia_str(self):
        self.assertEqual(str(self.mat_mates), "Matemàtiques")

    def test_alumne_str_and_curs(self):
        self.assertEqual(str(self.alumne1), "Marc Soler (ESO)")
        self.assertEqual(str(self.alumne2), "Laia Soler (1r Batxillerat)")

    def test_professor_get_preu_hora(self):
        self.assertEqual(self.professor.get_preu_hora(1), Decimal('12.00'))
        self.assertEqual(self.professor.get_preu_hora(2), Decimal('16.00'))
        self.assertEqual(self.professor.get_preu_hora(3), Decimal('21.00'))
        self.assertEqual(self.professor.get_preu_hora(4), Decimal('25.00'))
        self.assertEqual(self.professor.get_preu_hora(6), Decimal('25.00'))
        self.assertEqual(self.professor.get_preu_hora(0), Decimal('0.00'))

    def test_classe_cost_professor(self):
        # Classe de 60 min amb 1 alumne -> 12€
        c1 = Classe.objects.create(
            data=datetime.date.today(),
            hora_inici=datetime.time(16, 0),
            durada_minuts=60,
            professor=self.professor
        )
        c1.alumnes.add(self.alumne1)
        self.assertEqual(c1.cost_professor, 12.0)

        # Classe de 90 minuts amb 2 alumnes -> 16€ * 1.5h = 24€
        c2 = Classe.objects.create(
            data=datetime.date.today(),
            hora_inici=datetime.time(17, 30),
            durada_minuts=90,
            professor=self.professor
        )
        c2.alumnes.add(self.alumne1, self.alumne2)
        self.assertEqual(c2.cost_professor, 24.0)

    def test_pagament_alumne_and_saldo(self):
        # Pagament pack 8h compartit entre germans
        p1 = PagamentAlumne.objects.create(
            data=datetime.date.today(),
            tipus_pack='8',
            hores_pagades=Decimal('8.00'),
            import_pagat=Decimal('120.00'),
            metode_pagament='Transferencia'
        )
        p1.alumnes.add(self.alumne1, self.alumne2)

        # Abans de classes, alumne1 té 8h pagades i 0h fetes -> saldo 8h
        self.assertEqual(self.alumne1.total_hores_pagades, Decimal('8.00'))
        self.assertEqual(self.alumne1.total_hores_fetes, Decimal('0.00'))
        self.assertEqual(self.alumne1.saldo_hores, 8.0)

        # Fer 1 classe de 60 min (1h)
        c1 = Classe.objects.create(
            data=datetime.date.today(),
            hora_inici=datetime.time(16, 0),
            durada_minuts=60,
            professor=self.professor
        )
        c1.alumnes.add(self.alumne1)

        # Saldo restant: 8h - 1h = 7.0h
        self.assertEqual(self.alumne1.total_hores_fetes, Decimal('1.00'))
        self.assertEqual(self.alumne1.saldo_hores, 7.0)

    def test_classe_form_validation(self):
        form_data = {
            'alumnes': [self.alumne1.pk, self.alumne2.pk],
            'data': datetime.date.today(),
            'hora_inici': '17:00',
            'durada_minuts': 60,
            'comentaris': 'Repàs examen de funcions'
        }
        form = ClasseForm(data=form_data)
        self.assertTrue(form.is_valid(), form.errors)

    def test_pagament_form_validation(self):
        form_data = {
            'alumnes': [self.alumne1.pk],
            'data': datetime.date.today(),
            'tipus_pack': '4',
            'hores_pagades': '4.00',
            'import_pagat': '60.00',
            'metode_pagament': 'Bizum',
            'concepte': 'Mensualitat Novembre'
        }
        form = PagamentAlumneForm(data=form_data)
        self.assertTrue(form.is_valid(), form.errors)

    def test_command_crear_materies(self):
        call_command('crear_materies')
        self.assertTrue(Materia.objects.filter(nom="Física").exists())
        self.assertTrue(Materia.objects.filter(nom="Química").exists())
        self.assertTrue(Materia.objects.filter(nom="Filosofia").exists())


@override_settings(ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'])
class AuthAndAccessTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='profe_test',
            password='old_password_123',
            email='profe@example.com',
        )
        self.professor = Professor.objects.create(
            user=self.user,
            nom='Profe',
            cognoms='Test',
            email='profe@example.com',
        )
        self.alumne = Alumne.objects.create(nom='Pau', cognoms='Roca', curs='1ESO')

    def test_anonymous_cannot_see_register_buttons_or_access_views(self):
        home_resp = self.client.get(reverse('home'))
        self.assertEqual(home_resp.status_code, 200)
        self.assertNotContains(home_resp, reverse('registro_alumne'))
        self.assertNotContains(home_resp, reverse('pagament_pares'))
        self.assertNotContains(home_resp, reverse('dashboard_profe'))
        self.assertContains(home_resp, reverse('login'))

        for url_name in ['dashboard_profe', 'registro_alumne', 'pagament_pares', 'liquidacio']:
            url = reverse(url_name)
            resp = self.client.get(url)
            self.assertRedirects(resp, f"{reverse('login')}?next={url}")

        # Verify anonymous POST cannot create records
        post_alumne = self.client.post(reverse('registro_alumne'), {'nom': 'Hacker', 'cognoms': 'Test', 'curs': '1ESO'})
        self.assertRedirects(post_alumne, f"{reverse('login')}?next={reverse('registro_alumne')}")
        self.assertFalse(Alumne.objects.filter(nom='Hacker').exists())

        # Verify verify_email for alumne requires login
        session = self.client.session
        session['registration_data'] = {'nom': 'Test', 'cognoms': 'Test'}
        session['verification_code'] = '123456'
        session['registration_type'] = 'alumne'
        session.save()
        verify_resp = self.client.get(reverse('verify_email'))
        self.assertRedirects(verify_resp, reverse('login'))

    def test_authenticated_user_can_see_buttons_and_access_views(self):
        self.client.force_login(self.user)
        home_resp = self.client.get(reverse('home'))
        self.assertEqual(home_resp.status_code, 200)
        self.assertContains(home_resp, reverse('registro_alumne'))
        self.assertNotContains(home_resp, reverse('pagament_pares'))
        self.assertContains(home_resp, reverse('dashboard_profe'))

        for url_name in ['dashboard_profe', 'registro_alumne']:
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200)

        for admin_only in ['pagament_pares', 'pagaments_professors', 'liquidacio']:
            resp = self.client.get(reverse(admin_only))
            self.assertRedirects(resp, reverse('home'))

    def test_admin_from_env_has_professor_profile_and_can_register_classe(self):
        admin_username = os.getenv('Django_Admin')
        self.assertTrue(admin_username)
        admin_user = User.objects.get(username=admin_username)
        self.assertTrue(admin_user.is_superuser)
        self.assertTrue(hasattr(admin_user, 'professor_profile'))

        self.client.force_login(admin_user)
        dash_resp = self.client.get(reverse('dashboard_profe'))
        self.assertEqual(dash_resp.status_code, 200)

        post_resp = self.client.post(reverse('dashboard_profe'), {
            'alumnes': [self.alumne.pk],
            'data': datetime.date.today().isoformat(),
            'hora_inici': '17:00',
            'durada_minuts': 60,
            'comentaris': 'Classe admin',
        })
        self.assertRedirects(post_resp, reverse('dashboard_profe'))
        self.assertTrue(Classe.objects.filter(professor=admin_user.professor_profile, comentaris='Classe admin').exists())

    def test_password_reset_flow(self):
        login_resp = self.client.get(reverse('login'))
        self.assertContains(login_resp, reverse('password_reset'))

        reset_resp = self.client.post(reverse('password_reset'), {'email': 'profe@example.com'})
        self.assertRedirects(reset_resp, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)

        match = re.search(r'https?://[^/]+(/reset/[^\s]+)', mail.outbox[0].body)
        self.assertIsNotNone(match)
        confirm_url = match.group(1)

        # Follow redirect from Django's PasswordResetConfirmView to token-in-session URL
        confirm_get = self.client.get(confirm_url, follow=True)
        self.assertEqual(confirm_get.status_code, 200)
        final_url = confirm_get.redirect_chain[-1][0]

        confirm_post = self.client.post(final_url, {
            'new_password1': 'NovaContrasenya!2026',
            'new_password2': 'NovaContrasenya!2026',
        })
        self.assertRedirects(confirm_post, reverse('password_reset_complete'))

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('NovaContrasenya!2026'))

    def test_persistent_session_cookie_on_login(self):
        resp_remember = self.client.post(reverse('login'), {
            'username': 'profe_test',
            'password': 'old_password_123',
            'remember_me': 'on',
        })
        self.assertRedirects(resp_remember, reverse('home'))
        cookie = resp_remember.cookies[settings.SESSION_COOKIE_NAME]
        self.assertEqual(cookie['max-age'], settings.SESSION_COOKIE_AGE)
        self.assertFalse(self.client.session.get_expire_at_browser_close())

        self.client.logout()
        resp_no_remember = self.client.post(reverse('login'), {
            'username': 'profe_test',
            'password': 'old_password_123',
        })
        self.assertRedirects(resp_no_remember, reverse('home'))
        cookie_no_remember = resp_no_remember.cookies[settings.SESSION_COOKIE_NAME]
        self.assertEqual(cookie_no_remember['max-age'], '')
        self.assertTrue(self.client.session.get_expire_at_browser_close())


@override_settings(ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'])
class EditAndAuditLogTests(TestCase):
    def setUp(self):
        self.mat_mates = Materia.objects.create(nom="Matemàtiques")
        self.user_prof1 = User.objects.create_user(username="prof1", password="pw1")
        self.prof1 = Professor.objects.create(user=self.user_prof1, nom="Marta", cognoms="Puig")
        self.user_prof2 = User.objects.create_user(username="prof2", password="pw2")
        self.prof2 = Professor.objects.create(user=self.user_prof2, nom="Jordi", cognoms="Vila")
        self.staff_user = User.objects.create_superuser(username="admin_staff", password="pw3", email="admin@example.com")

        self.alumne = Alumne.objects.create(
            nom="Pol",
            cognoms="Martí",
            curs="2ESO",
            nom_pare="Carme",
            telefon_pare="600000001",
            preu_per_hora=Decimal("15.00"),
        )
        self.alumne.materies.add(self.mat_mates)

        self.classe = Classe.objects.create(
            data=datetime.date(2026, 11, 20),
            hora_inici=datetime.time(17, 0),
            durada_minuts=60,
            professor=self.prof1,
            comentaris="Inicial",
        )
        self.classe.alumnes.add(self.alumne)

        self.pagament = PagamentAlumne.objects.create(
            recaudador=self.user_prof1,
            data=datetime.date(2026, 11, 20),
            tipus_pack="4",
            hores_pagades=Decimal("4.00"),
            import_pagat=Decimal("60.00"),
            metode_pagament="Efectiu",
            concepte="Pack novembre",
        )
        self.pagament.alumnes.add(self.alumne)

    def test_professor_can_edit_alumne_and_logs_change(self):
        self.client.force_login(self.user_prof1)
        resp_list = self.client.get(reverse('llista_alumnes'))
        self.assertEqual(resp_list.status_code, 200)
        self.assertContains(resp_list, "Pol Martí")

        resp_edit = self.client.post(reverse('editar_alumne', args=[self.alumne.pk]), {
            'nom': 'Pol',
            'cognoms': 'Martí Solé',
            'curs': '3ESO',
            'materies': [self.mat_mates.pk],
            'telefon': '',
            'nom_pare': 'Carme',
            'telefon_pare': '699999999',
            'email_pare': '',
            'adreca': '',
            'nom_centre': 'INS Prova',
            'preu_per_hora': '99.00',  # Non-staff cannot alter price
            'actiu': 'on',
        })
        self.assertRedirects(resp_edit, reverse('llista_alumnes'))

        self.alumne.refresh_from_db()
        self.assertEqual(self.alumne.cognoms, 'Martí Solé')
        self.assertEqual(self.alumne.curs, '3ESO')
        self.assertEqual(self.alumne.preu_per_hora, Decimal("15.00"))

        log = RegistreCanvi.objects.get(model_nom='Alumne', objecte_id=self.alumne.pk)
        self.assertEqual(log.accio, 'EDITAT')
        self.assertEqual(log.usuari, self.user_prof1)
        self.assertEqual(log.valors_anteriors['cognoms'], 'Martí')
        self.assertEqual(log.valors_nous['cognoms'], 'Martí Solé')
        self.assertEqual(log.valors_anteriors['curs'], '2ESO')
        self.assertEqual(log.valors_nous['curs'], '3ESO')

    def test_professor_can_edit_own_classe_and_keeps_only_latest_version(self):
        self.client.force_login(self.user_prof1)
        resp = self.client.post(reverse('editar_classe', args=[self.classe.pk]), {
            'alumnes': [self.alumne.pk],
            'data': '2026-11-20',
            'hora_inici': '18:00',
            'durada_minuts': '90',
            'comentaris': 'Corregida hora i durada',
        })
        self.assertRedirects(resp, reverse('dashboard_profe'))
        self.assertEqual(Classe.objects.count(), 1)

        self.classe.refresh_from_db()
        self.assertEqual(self.classe.durada_minuts, 90)
        self.assertEqual(self.classe.hora_inici, datetime.time(18, 0))

        log = RegistreCanvi.objects.get(model_nom='Classe', objecte_id=self.classe.pk)
        self.assertEqual(log.accio, 'EDITAT')
        self.assertEqual(log.usuari, self.user_prof1)
        self.assertEqual(log.valors_anteriors['durada_minuts'], 60)
        self.assertEqual(log.valors_nous['durada_minuts'], 90)

    def test_other_professor_cannot_edit_or_delete_classe(self):
        self.client.force_login(self.user_prof2)
        resp_edit = self.client.post(reverse('editar_classe', args=[self.classe.pk]), {
            'alumnes': [self.alumne.pk],
            'data': '2026-11-20',
            'hora_inici': '19:00',
            'durada_minuts': '30',
        })
        self.assertRedirects(resp_edit, reverse('dashboard_profe'))
        self.classe.refresh_from_db()
        self.assertEqual(self.classe.durada_minuts, 60)

        resp_del = self.client.post(reverse('eliminar_classe', args=[self.classe.pk]))
        self.assertRedirects(resp_del, reverse('dashboard_profe'))
        self.assertTrue(Classe.objects.filter(pk=self.classe.pk).exists())
        self.assertFalse(RegistreCanvi.objects.filter(model_nom='Classe').exists())

    def test_delete_classe_and_pagament_logs_initial_values_and_user(self):
        self.client.force_login(self.user_prof1)
        classe_id = self.classe.pk
        resp_del_classe = self.client.post(reverse('eliminar_classe', args=[classe_id]))
        self.assertRedirects(resp_del_classe, reverse('dashboard_profe'))
        self.assertFalse(Classe.objects.filter(pk=classe_id).exists())

        log_c = RegistreCanvi.objects.get(model_nom='Classe', objecte_id=classe_id, accio='ELIMINAT')
        self.assertEqual(log_c.usuari, self.user_prof1)
        self.assertEqual(log_c.valors_anteriors['durada_minuts'], 60)
        self.assertEqual(log_c.valors_anteriors['comentaris'], 'Inicial')
        self.assertIn(str(self.alumne), log_c.valors_anteriors['alumnes'])

        self.client.force_login(self.staff_user)
        pag_id = self.pagament.pk
        resp_del_pag = self.client.post(reverse('eliminar_pagament', args=[pag_id]))
        self.assertRedirects(resp_del_pag, reverse('pagament_pares'))
        self.assertFalse(PagamentAlumne.objects.filter(pk=pag_id).exists())

        log_p = RegistreCanvi.objects.get(model_nom='PagamentAlumne', objecte_id=pag_id, accio='ELIMINAT')
        self.assertEqual(log_p.usuari, self.staff_user)
        self.assertEqual(log_p.valors_anteriors['import_pagat'], '60.00')
        self.assertEqual(log_p.valors_anteriors['hores_pagades'], '4.00')
        self.assertEqual(log_p.valors_anteriors['concepte'], 'Pack novembre')

    def test_edit_pagament_keeps_latest_version_and_changelog_view_displays_who_and_when(self):
        self.client.force_login(self.staff_user)
        resp_edit = self.client.post(reverse('editar_pagament', args=[self.pagament.pk]), {
            'alumnes': [self.alumne.pk],
            'data': '2026-11-20',
            'tipus_pack': '8',
            'hores_pagades': '8.00',
            'import_pagat': '110.00',
            'metode_pagament': 'Bizum',
            'concepte': 'Pack ampliat',
        })
        self.assertRedirects(resp_edit, reverse('pagament_pares'))
        self.assertEqual(PagamentAlumne.objects.count(), 1)
        self.pagament.refresh_from_db()
        self.assertEqual(self.pagament.import_pagat, Decimal("110.00"))

        resp_log = self.client.get(reverse('registre_canvis') + '?model=PagamentAlumne')
        self.assertEqual(resp_log.status_code, 200)
        self.assertContains(resp_log, "admin_staff")
        self.assertContains(resp_log, "110.00")
        self.assertContains(resp_log, "60.00")

    def test_admin_edit_and_delete_are_audited(self):
        self.client.force_login(self.staff_user)
        admin_edit_url = reverse('admin:gestio_classe_change', args=[self.classe.pk])
        resp = self.client.post(admin_edit_url, {
            'data': '2026-11-21',
            'hora_inici': '17:00:00',
            'durada_minuts': 120,
            'professor': self.prof1.pk,
            'alumnes': [self.alumne.pk],
            'comentaris': 'Editat des de admin',
        })
        self.assertEqual(resp.status_code, 302)
        log = RegistreCanvi.objects.get(model_nom='Classe', objecte_id=self.classe.pk, accio='EDITAT')
        self.assertEqual(log.usuari, self.staff_user)
        self.assertEqual(log.valors_anteriors['durada_minuts'], 60)
        self.assertEqual(log.valors_nous['durada_minuts'], 120)

        admin_del_url = reverse('admin:gestio_classe_delete', args=[self.classe.pk])
        resp_del = self.client.post(admin_del_url, {'post': 'yes'})
        self.assertEqual(resp_del.status_code, 302)
        self.assertFalse(Classe.objects.filter(pk=self.classe.pk).exists())
        log_del = RegistreCanvi.objects.get(model_nom='Classe', objecte_id=self.classe.pk, accio='ELIMINAT')
        self.assertEqual(log_del.usuari, self.staff_user)
        self.assertEqual(log_del.valors_anteriors['comentaris'], 'Editat des de admin')


@override_settings(ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'])
class SalaryLiquidationsAndAdminRoleTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser(username="superadmin", password="pw", email="a@example.com")
        self.user_p1 = User.objects.create_user(username="p1", password="pw")
        self.prof1 = Professor.objects.create(user=self.user_p1, nom="Clara", cognoms="Font", preu_1_alumne=Decimal("15.00"))
        self.user_p2 = User.objects.create_user(username="p2", password="pw")
        self.prof2 = Professor.objects.create(user=self.user_p2, nom="Biel", cognoms="Costa", preu_1_alumne=Decimal("12.00"))

        self.alumne = Alumne.objects.create(nom="Núria", cognoms="Valls", curs="2ESO")

        # Novembre 2026: classe prof1 (15€), pagament pares (100€)
        c1 = Classe.objects.create(data=datetime.date(2026, 11, 10), hora_inici=datetime.time(17, 0), durada_minuts=60, professor=self.prof1)
        c1.alumnes.add(self.alumne)
        p1 = PagamentAlumne.objects.create(recaudador=self.admin_user, data=datetime.date(2026, 11, 10), tipus_pack="4", hores_pagades=Decimal("4.00"), import_pagat=Decimal("100.00"))
        p1.alumnes.add(self.alumne)

        # Desembre 2026: classe prof2 (12€)
        c2 = Classe.objects.create(data=datetime.date(2026, 12, 2), hora_inici=datetime.time(18, 0), durada_minuts=60, professor=self.prof2)
        c2.alumnes.add(self.alumne)

    def test_non_admin_cannot_register_payments_and_admin_toggle_grants_full_web_admin(self):
        self.client.force_login(self.user_p1)
        self.assertRedirects(self.client.get(reverse('pagament_pares')), reverse('home'))
        self.assertRedirects(self.client.get(reverse('pagaments_professors')), reverse('home'))
        self.assertRedirects(self.client.get(reverse('liquidacio')), reverse('home'))

        # Superadmin promotes prof1 to admin via toggle endpoint
        self.client.force_login(self.admin_user)
        resp_toggle = self.client.post(reverse('toggle_professor_admin', args=[self.prof1.pk]))
        self.assertRedirects(resp_toggle, reverse('liquidacio'))
        self.prof1.refresh_from_db()
        self.user_p1.refresh_from_db()
        self.assertTrue(self.prof1.es_admin)
        self.assertTrue(self.user_p1.is_staff)

        # Now prof1 sees & accesses pagament_pares, pagaments_professors, and liquidacio
        self.client.force_login(self.user_p1)
        self.assertEqual(self.client.get(reverse('pagament_pares')).status_code, 200)
        self.assertEqual(self.client.get(reverse('pagaments_professors')).status_code, 200)
        self.assertEqual(self.client.get(reverse('liquidacio')).status_code, 200)

    def test_register_edit_delete_salary_payment_and_liquidacio_totals(self):
        self.client.force_login(self.admin_user)
        resp_create = self.client.post(reverse('pagaments_professors'), {
            'professor': self.prof1.pk,
            'data': '2026-11-15',
            'import_pagat': '15.00',
            'metode_pagament': 'Transferencia',
            'concepte': 'Salari novembre',
        })
        self.assertRedirects(resp_create, reverse('pagaments_professors'))
        pp = PagamentProfessor.objects.get(professor=self.prof1)

        # Liquidació total: ingressos=100, meritat=15+12=27, pagat=15, marge=73, flux=85
        resp_liq = self.client.get(reverse('liquidacio'))
        self.assertEqual(resp_liq.status_code, 200)
        self.assertEqual(resp_liq.context['total_recaptat'], Decimal('100.00'))
        self.assertEqual(resp_liq.context['total_cost_professors'], Decimal('27.00'))
        self.assertEqual(resp_liq.context['total_pagat_professors'], Decimal('15.00'))
        self.assertEqual(resp_liq.context['marge_net'], Decimal('73.00'))
        self.assertEqual(resp_liq.context['flux_caixa'], Decimal('85.00'))
        self.assertEqual(len(resp_liq.context['desglossament_mensual']), 2)
        self.assertEqual(len(resp_liq.context['desglossament_setmanal']), 2)

        # Filtre mensual (2026-11)
        resp_mes = self.client.get(reverse('liquidacio') + '?periode=mes&mes=2026-11')
        self.assertEqual(resp_mes.context['total_recaptat'], Decimal('100.00'))
        self.assertEqual(resp_mes.context['total_cost_professors'], Decimal('15.00'))
        self.assertEqual(resp_mes.context['total_pagat_professors'], Decimal('15.00'))

        # Filtre setmanal (2026-W49: 2026-12-02)
        resp_set = self.client.get(reverse('liquidacio') + '?periode=setmana&setmana=2026-W49')
        self.assertEqual(resp_set.context['total_recaptat'], Decimal('0.00'))
        self.assertEqual(resp_set.context['total_cost_professors'], Decimal('12.00'))

        # Edit and delete salary payment -> audited in RegistreCanvi
        self.client.post(reverse('editar_pagament_professor', args=[pp.pk]), {
            'professor': self.prof1.pk,
            'data': '2026-11-15',
            'import_pagat': '20.00',
            'metode_pagament': 'Efectiu',
            'concepte': 'Salari corregit',
        })
        self.assertTrue(RegistreCanvi.objects.filter(model_nom='PagamentProfessor', objecte_id=pp.pk, accio='EDITAT').exists())

        self.client.post(reverse('eliminar_pagament_professor', args=[pp.pk]))
        self.assertFalse(PagamentProfessor.objects.filter(pk=pp.pk).exists())
        self.assertTrue(RegistreCanvi.objects.filter(model_nom='PagamentProfessor', objecte_id=pp.pk, accio='ELIMINAT').exists())

    def test_liquidacio_pdf_download(self):
        self.client.force_login(self.admin_user)
        for query in ['', '?periode=mes&mes=2026-11', '?periode=setmana&setmana=2026-W49']:
            resp = self.client.get(reverse('liquidacio_pdf') + query)
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp['Content-Type'], 'application/pdf')
            self.assertTrue(resp.content.startswith(b'%PDF-'))

    def test_professor_dashboard_shows_paid_salaries_and_monthly_weekly_breakdown(self):
        # Add a December class and a salary payment for prof1
        c_dec = Classe.objects.create(data=datetime.date(2026, 12, 3), hora_inici=datetime.time(16, 0), durada_minuts=90, professor=self.prof1)
        c_dec.alumnes.add(self.alumne)
        PagamentProfessor.objects.create(
            professor=self.prof1,
            data=datetime.date(2026, 11, 20),
            import_pagat=Decimal('15.00'),
            metode_pagament='Bizum',
            concepte='Salari novembre Clara',
        )

        self.client.force_login(self.user_p1)
        resp = self.client.get(reverse('dashboard_profe'))
        self.assertEqual(resp.status_code, 200)

        # Total earned: 15.00 (Nov 1h) + 22.50 (Dec 1.5h) = 37.50, paid: 15.00, pending: 22.50
        self.assertEqual(resp.context['total_meritat'], Decimal('37.50'))
        self.assertEqual(resp.context['total_pagat'], Decimal('15.00'))
        self.assertEqual(resp.context['pendent_cobrar'], Decimal('22.50'))
        self.assertEqual(len(resp.context['resum_mensual']), 2)
        self.assertEqual(len(resp.context['resum_setmanal']), 3)
        self.assertContains(resp, 'Salari novembre Clara')
        self.assertContains(resp, '15.00 €')
        self.assertContains(resp, '37.50 €')


@override_settings(ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'])
class BusinessExpensesAndResponsiveMenuTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser(username="admin_exp", password="pw", email="admin@example.com")
        self.user_prof = User.objects.create_user(username="prof_exp", password="pw")
        self.prof = Professor.objects.create(user=self.user_prof, nom="Marc", cognoms="Pla", preu_1_alumne=Decimal("15.00"))
        self.alumne = Alumne.objects.create(nom="Elena", cognoms="Boix", curs="3ESO")

        # Novembre 2026: ingrés 500€, salari meritat 15€, salari pagat 15€
        c1 = Classe.objects.create(data=datetime.date(2026, 11, 12), hora_inici=datetime.time(17, 0), durada_minuts=60, professor=self.prof)
        c1.alumnes.add(self.alumne)
        p1 = PagamentAlumne.objects.create(recaudador=self.admin_user, data=datetime.date(2026, 11, 12), tipus_pack="8", hores_pagades=Decimal("8.00"), import_pagat=Decimal("500.00"))
        p1.alumnes.add(self.alumne)
        PagamentProfessor.objects.create(professor=self.prof, data=datetime.date(2026, 11, 15), import_pagat=Decimal("15.00"))

    def test_non_admin_cannot_access_despeses_negoci(self):
        self.client.force_login(self.user_prof)
        self.assertRedirects(self.client.get(reverse('despeses_negoci')), reverse('home'))
        resp_home = self.client.get(reverse('home'))
        self.assertContains(resp_home, 'id="nav-toggle"')
        self.assertContains(resp_home, 'Gestió Docent')
        self.assertNotContains(resp_home, 'Administració i Finances')

    def test_admin_can_create_filter_edit_delete_despeses_and_liquidacio_updates(self):
        self.client.force_login(self.admin_user)

        # Recurrent amb factura (lloguer)
        resp_lloguer = self.client.post(reverse('despeses_negoci'), {
            'concepte': 'Lloguer local octubre',
            'pagat_per': self.admin_user.pk,
            'categoria': 'LLOGUER',
            'periodicitat': 'RECURRENT',
            'import_pagat': '200.00',
            'data': '2026-11-05',
            'metode_pagament': 'Domiciliacio',
            'te_factura': 'on',
            'numero_factura': 'F-2026-11',
            'proveidor': 'Immobiliària Central',
        })
        self.assertRedirects(resp_lloguer, reverse('despeses_negoci'))

        # Puntual sense factura
        resp_aigua = self.client.post(reverse('despeses_negoci'), {
            'concepte': 'Garrafes aigua puntuals',
            'pagat_per': self.user_prof.pk,
            'categoria': 'SUBMINISTRAMENTS',
            'periodicitat': 'PUNTUAL',
            'import_pagat': '30.00',
            'data': '2026-11-18',
            'metode_pagament': 'Efectiu',
        })
        self.assertRedirects(resp_aigua, reverse('despeses_negoci'))

        d_lloguer = DespesaNegoci.objects.get(concepte='Lloguer local octubre')
        d_aigua = DespesaNegoci.objects.get(concepte='Garrafes aigua puntuals')
        self.assertEqual(d_lloguer.pagat_per, self.admin_user)
        self.assertEqual(d_aigua.pagat_per, self.user_prof)
        self.assertTrue(d_lloguer.te_factura)
        self.assertEqual(d_lloguer.periodicitat, 'RECURRENT')
        self.assertFalse(d_aigua.te_factura)
        self.assertEqual(d_aigua.periodicitat, 'PUNTUAL')

        # Filtres a la llista de despeses (mes=2026-11)
        resp_rec = self.client.get(reverse('despeses_negoci') + '?mes=2026-11&periodicitat=RECURRENT')
        self.assertContains(resp_rec, 'Lloguer local octubre')
        self.assertContains(resp_rec, 'admin_exp')
        self.assertNotContains(resp_rec, 'Garrafes aigua puntuals')

        resp_no_fac = self.client.get(reverse('despeses_negoci') + '?mes=2026-11&factura=no')
        self.assertContains(resp_no_fac, 'Garrafes aigua puntuals')
        self.assertContains(resp_no_fac, 'Marc Pla')
        self.assertNotContains(resp_no_fac, 'Lloguer local octubre')
        self.assertContains(resp_no_fac, 'Desglossament setmanal')

        # Liquidació total: ingressos=500, salaris=15, despeses_negoci=230 -> despesa_total=245, marge=255, flux=255
        resp_liq = self.client.get(reverse('liquidacio') + '?periode=tot')
        self.assertEqual(resp_liq.status_code, 200)
        self.assertContains(resp_liq, 'Marc Pla')
        self.assertEqual(resp_liq.context['total_despeses_negoci'], Decimal('230.00'))
        self.assertEqual(resp_liq.context['total_despeses_empresa'], Decimal('245.00'))
        self.assertEqual(resp_liq.context['marge_net'], Decimal('255.00'))
        self.assertEqual(resp_liq.context['flux_caixa'], Decimal('255.00'))
        self.assertEqual(resp_liq.context['desglossament_mensual'][0]['despeses_negoci'], Decimal('230.00'))
        self.assertEqual(resp_liq.context['desglossament_mensual'][0]['marge'], Decimal('255.00'))

        # PDF inclou despeses sense errors
        resp_pdf = self.client.get(reverse('liquidacio_pdf'))
        self.assertEqual(resp_pdf.status_code, 200)
        self.assertTrue(resp_pdf.content.startswith(b'%PDF-'))

        # Menú superadmin té submenús mòbil separats i botó seleccionar/desseleccionar tots els profes
        self.assertContains(resp_liq, 'Gestió Docent')
        self.assertContains(resp_liq, 'Administració i Finances')
        self.assertContains(resp_liq, reverse('despeses_negoci'))
        self.assertContains(resp_liq, 'id="toggle-all-profs-btn"')
        self.assertContains(resp_liq, 'toggleAllProfs()')

        # Editar i eliminar despesa -> registrat a RegistreCanvi
        self.client.post(reverse('editar_despesa_negoci', args=[d_aigua.pk]), {
            'concepte': 'Garrafes aigua puntuals',
            'pagat_per': self.admin_user.pk,
            'categoria': 'SUBMINISTRAMENTS',
            'periodicitat': 'PUNTUAL',
            'import_pagat': '35.00',
            'data': '2026-11-18',
            'metode_pagament': 'Efectiu',
        })
        self.assertTrue(RegistreCanvi.objects.filter(model_nom='DespesaNegoci', objecte_id=d_aigua.pk, accio='EDITAT').exists())

        self.client.post(reverse('eliminar_despesa_negoci', args=[d_aigua.pk]))
        self.assertFalse(DespesaNegoci.objects.filter(pk=d_aigua.pk).exists())
        self.assertTrue(RegistreCanvi.objects.filter(model_nom='DespesaNegoci', objecte_id=d_aigua.pk, accio='ELIMINAT').exists())

    def test_required_fields_across_all_forms(self):
        # DespesaNegociForm: pagat_per, concepte, import_pagat, data obligatoris
        despesa_empty = DespesaNegociForm(data={})
        self.assertFalse(despesa_empty.is_valid())
        for field in ('concepte', 'pagat_per', 'import_pagat', 'data', 'categoria', 'periodicitat', 'metode_pagament'):
            self.assertIn(field, despesa_empty.errors)

        # ProfessorRegistrationForm: username, password, confirm_password, nom, cognoms, email obligatoris
        profe_empty = ProfessorRegistrationForm(data={})
        self.assertFalse(profe_empty.is_valid())
        for field in ('username', 'password', 'confirm_password', 'nom', 'cognoms', 'email'):
            self.assertIn(field, profe_empty.errors)

        # ClasseForm: alumnes, data, hora_inici, durada_minuts obligatoris
        classe_empty = ClasseForm(data={})
        self.assertFalse(classe_empty.is_valid())
        for field in ('alumnes', 'data', 'hora_inici', 'durada_minuts'):
            self.assertIn(field, classe_empty.errors)

        # AlumneRegistrationForm: nom, cognoms, curs obligatoris
        alumne_empty = AlumneRegistrationForm(data={})
        self.assertFalse(alumne_empty.is_valid())
        for field in ('nom', 'cognoms', 'curs'):
            self.assertIn(field, alumne_empty.errors)

        # PagamentAlumneForm: alumnes, recaudador, data, tipus_pack, hores_pagades, import_pagat, metode_pagament obligatoris
        pag_alumne_empty = PagamentAlumneForm(data={})
        self.assertFalse(pag_alumne_empty.is_valid())
        for field in ('alumnes', 'recaudador', 'data', 'tipus_pack', 'hores_pagades', 'import_pagat', 'metode_pagament'):
            self.assertIn(field, pag_alumne_empty.errors)

        # PagamentProfessorForm: professor, data, import_pagat, metode_pagament obligatoris
        pag_prof_empty = PagamentProfessorForm(data={})
        self.assertFalse(pag_prof_empty.is_valid())
        for field in ('professor', 'data', 'import_pagat', 'metode_pagament'):
            self.assertIn(field, pag_prof_empty.errors)

    def test_dashboard_profe_pagination_and_month_filter(self):
        self.client.force_login(self.user_prof)
        today = datetime.date.today()
        # Crea 12 classes al mes actual i 1 classe en 7 mesos diferents anteriors
        for i in range(12):
            c = Classe.objects.create(
                data=today,
                hora_inici=datetime.time(9 + (i % 8), 0),
                durada_minuts=60,
                professor=self.prof,
                comentaris=f"Classe actual {i}",
            )
            c.alumnes.add(self.alumne)

        for m_offset in range(1, 8):
            y = today.year
            m = today.month - m_offset
            while m <= 0:
                m += 12
                y -= 1
            c_old = Classe.objects.create(
                data=datetime.date(y, m, 10),
                hora_inici=datetime.time(16, 0),
                durada_minuts=60,
                professor=self.prof,
                comentaris=f"Classe antiga {m_offset}",
            )
            c_old.alumnes.add(self.alumne)

        # Per defecte: màxim 2 mesos i màxim 10 classes del mes actual
        resp_default = self.client.get(reverse('dashboard_profe'))
        self.assertEqual(resp_default.status_code, 200)
        self.assertEqual(len(resp_default.context['resum_mensual']), 2)
        self.assertTrue(resp_default.context['has_more_mesos'])
        self.assertContains(resp_default, '+6')
        self.assertEqual(len(resp_default.context['classes_visibles']), 10)
        self.assertEqual(resp_default.context['total_classes_mes'], 12)
        self.assertTrue(resp_default.context['has_more_classes'])
        self.assertContains(resp_default, '+10')

        # +6 mesos (2+6=8) i +10 classes
        resp_more = self.client.get(reverse('dashboard_profe') + '?mesos_limit=8&classes_limit=20')
        self.assertEqual(len(resp_more.context['resum_mensual']), 8)
        self.assertFalse(resp_more.context['has_more_mesos'])
        self.assertEqual(len(resp_more.context['classes_visibles']), 12)
        self.assertFalse(resp_more.context['has_more_classes'])

        # Clicar un altre mes (novembre 2026: c1 del setUp + c_old amb m_offset=1) mostra només les classes i setmanes d'aquell mes
        resp_nov = self.client.get(reverse('dashboard_profe') + '?mes=2026-11')
        self.assertEqual(resp_nov.context['mes_sel'], '2026-11')
        self.assertEqual(len(resp_nov.context['classes_visibles']), 2)
        self.assertEqual(len(resp_nov.context['resum_setmanal']), 1)

    def test_ingressos_view_filters_and_pagination(self):
        self.client.force_login(self.user_prof)
        self.assertRedirects(self.client.get(reverse('ingressos')), reverse('home'))

        self.client.force_login(self.admin_user)
        alumne2 = Alumne.objects.create(nom="Oriol", cognoms="Serra", curs="1BATX")
        today = datetime.date.today()

        for i in range(11):
            p = PagamentAlumne.objects.create(
                recaudador=self.user_prof if i % 2 == 0 else self.admin_user,
                data=today,
                tipus_pack="4",
                hores_pagades=Decimal("4.00"),
                import_pagat=Decimal("60.00"),
                concepte=f"Ingrés {i}",
            )
            p.alumnes.add(self.alumne if i < 6 else alumne2)

        # Per defecte: màxim 10 ingressos del mes actual + botó +10
        resp = self.client.get(reverse('ingressos'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.context['ingressos_visibles']), 10)
        self.assertTrue(resp.context['has_more_ingressos'])
        self.assertContains(resp, '+10')

        # Filtre per professor (recaudador) i alumne
        resp_filt = self.client.get(reverse('ingressos') + f'?recaudador={self.user_prof.pk}&alumne={alumne2.pk}')
        self.assertEqual(resp_filt.status_code, 200)
        for p in resp_filt.context['ingressos_visibles']:
            self.assertEqual(p.recaudador_id, self.user_prof.pk)
            self.assertTrue(p.alumnes.filter(pk=alumne2.pk).exists())

        # Exportació PDF i TSV d'ingressos
        resp_ing_pdf = self.client.get(reverse('ingressos_export', args=['pdf']))
        self.assertEqual(resp_ing_pdf.status_code, 200)
        self.assertTrue(resp_ing_pdf.content.startswith(b'%PDF-'))

        resp_ing_tsv = self.client.get(reverse('ingressos_export', args=['tsv']))
        self.assertEqual(resp_ing_tsv.status_code, 200)
        self.assertIn(b'RESUM MENSUAL', resp_ing_tsv.content)
        self.assertIn(b'TOTAL D\'INGRESSOS', resp_ing_tsv.content)

        # Registrar pagament escollint un altre professor com a recaudador
        resp_pag = self.client.post(reverse('pagament_pares'), {
            'alumnes': [self.alumne.pk],
            'recaudador': self.user_prof.pk,
            'data': today.isoformat(),
            'tipus_pack': '4',
            'hores_pagades': '4.00',
            'import_pagat': '65.00',
            'metode_pagament': 'Efectiu',
            'concepte': 'Cobrat per Marc',
        })
        self.assertRedirects(resp_pag, reverse('pagament_pares'))
        pag_marc = PagamentAlumne.objects.get(concepte='Cobrat per Marc')
        self.assertEqual(pag_marc.recaudador, self.user_prof)

    def test_classes_llista_filters_pagination_and_exports(self):
        self.client.force_login(self.user_prof)
        self.assertRedirects(self.client.get(reverse('classes_llista')), reverse('home'))

        self.client.force_login(self.admin_user)
        alumne2 = Alumne.objects.create(nom="Carla", cognoms="Vidal", curs="2BATX")
        today = datetime.date.today()

        for i in range(11):
            c = Classe.objects.create(
                data=today,
                hora_inici=datetime.time(9 + (i % 8), 0),
                durada_minuts=60,
                professor=self.prof,
                comentaris=f"Classe llista {i}",
            )
            c.alumnes.add(self.alumne if i < 6 else alumne2)

        resp = self.client.get(reverse('classes_llista'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.context['classes_visibles']), 10)
        self.assertTrue(resp.context['has_more_classes'])
        self.assertContains(resp, '+10')

        resp_filt = self.client.get(reverse('classes_llista') + f'?professor={self.prof.pk}&alumne={alumne2.pk}')
        self.assertEqual(resp_filt.status_code, 200)
        self.assertEqual(len(resp_filt.context['classes_visibles']), 5)

        # Multi-selecció d'alumnes
        resp_multi = self.client.get(reverse('classes_llista') + f'?alumne={self.alumne.pk}&alumne={alumne2.pk}&classes_limit=20')
        self.assertEqual(resp_multi.status_code, 200)
        self.assertEqual(len(resp_multi.context['classes_visibles']), 11)

        # Llista alumnes enllaça a classes filtrades
        resp_alumnes = self.client.get(reverse('llista_alumnes'))
        self.assertContains(resp_alumnes, f'{reverse("classes_llista")}?alumne={alumne2.pk}')

        resp_cls_pdf = self.client.get(reverse('classes_export', args=['pdf']))
        self.assertEqual(resp_cls_pdf.status_code, 200)
        self.assertTrue(resp_cls_pdf.content.startswith(b'%PDF-'))

        resp_cls_tsv = self.client.get(reverse('classes_export', args=['tsv']))
        self.assertEqual(resp_cls_tsv.status_code, 200)
        self.assertIn(b'RESUM MENSUAL', resp_cls_tsv.content)
        self.assertIn(b'TOTAL DE CLASSES', resp_cls_tsv.content)

    def test_classe_materia_creation_and_level_based_pricing(self):
        self.client.force_login(self.user_prof)
        today = datetime.date.today()

        # 1. Crear classe amb nova assignatura que no existeix a la llista
        resp_new_mat = self.client.post(reverse('dashboard_profe'), {
            'alumnes': [self.alumne.pk],  # 3ESO -> ESO
            'nova_materia': 'Robòtica Educativa',
            'data': today.isoformat(),
            'hora_inici': '18:00',
            'durada_minuts': 60,
        })
        self.assertRedirects(resp_new_mat, reverse('dashboard_profe'))
        mat_robotica = Materia.objects.get(nom='Robòtica Educativa')
        classe_eso = Classe.objects.get(professor=self.prof, materia=mat_robotica)
        # Per defecte ESO 1 alumne = 12.00 €/h
        self.assertEqual(classe_eso.cost_professor, 12.0)

        # 2. Admin modifica les tarifes per nivell del professor (Batxillerat 1 alumne = 18.00 €/h)
        nivell_batx = NivellEducatiu.objects.get(nom='Batxillerat')
        self.client.force_login(self.admin_user)
        resp_edit_prof = self.client.post(reverse('editar_professor', args=[self.prof.pk]), {
            'nom': self.prof.nom,
            'cognoms': self.prof.cognoms,
            'email': '',
            'telefon': '',
            'adreca': '',
            f'nivell_{nivell_batx.id}_preu_1_alumne': '18.00',
            f'nivell_{nivell_batx.id}_preu_2_alumnes': '22.00',
            f'nivell_{nivell_batx.id}_preu_3_alumnes': '26.00',
            f'nivell_{nivell_batx.id}_preu_4_alumnes': '30.00',
            f'nivell_{nivell_batx.id}_preu_5_mes_alumnes': '30.00',
        })
        self.assertRedirects(resp_edit_prof, reverse('admin_profes'))
        self.prof.refresh_from_db()

        alumne_batx = Alumne.objects.create(nom="Laia", cognoms="Pons", curs="1BATX")
        classe_batx = Classe.objects.create(
            data=today,
            hora_inici=datetime.time(19, 0),
            durada_minuts=60,
            professor=self.prof,
            materia=mat_robotica,
        )
        classe_batx.alumnes.add(alumne_batx)
        self.assertEqual(classe_batx.cost_professor, 18.0)

        # 3. Admin pot crear un nou nivell educatiu personalitzat amb subnivells i assignar-lo a un alumne
        resp_new_niv = self.client.post(reverse('nivells_educatius'), {
            'nom': 'Cicle Superior',
            'ordre': 5,
            'num_subnivells': 2,
            'preu_alumne_hora': '18.00',
            'preu_1_alumne': '14.00',
            'preu_2_alumnes': '18.00',
            'preu_3_alumnes': '22.00',
            'preu_4_alumnes': '24.00',
            'preu_5_mes_alumnes': '24.00',
        })
        self.assertRedirects(resp_new_niv, reverse('nivells_educatius'))
        nivell_cs = NivellEducatiu.objects.get(nom='Cicle Superior')
        form_alumne = AlumneRegistrationForm(data={
            'nom': 'Nil',
            'cognoms': 'Puig',
            'curs': f'N{nivell_cs.id}_2',
        })
        self.assertTrue(form_alumne.is_valid(), form_alumne.errors)
        alumne_cs = form_alumne.save()
        self.assertEqual(alumne_cs.nivell_educatiu_fk, nivell_cs)
        self.assertEqual(alumne_cs.get_curs_display(), '2n Cicle Superior')
        classe_cs = Classe.objects.create(data=today, hora_inici=datetime.time(20, 0), durada_minuts=60, professor=self.prof)
        classe_cs.alumnes.add(alumne_cs)
        self.assertEqual(classe_cs.cost_professor, 14.0)
        self.assertEqual(classe_cs.import_alumnes, 18.0)

        # 4. Els 4 nivells bàsics no es poden eliminar, però els personalitzats sí
        self.client.post(reverse('eliminar_nivell', args=[nivell_batx.id]))
        self.assertTrue(NivellEducatiu.objects.filter(pk=nivell_batx.id).exists())
        self.client.post(reverse('eliminar_nivell', args=[nivell_cs.id]))
        self.assertFalse(NivellEducatiu.objects.filter(pk=nivell_cs.id).exists())

        # 5. Import manual i meritat manual: no visibles ni aplicables per a profes normals, sí per a admins
        self.client.force_login(self.user_prof)
        resp_prof_get = self.client.get(reverse('dashboard_profe'))
        self.assertNotContains(resp_prof_get, 'id_import_manual')
        self.assertNotContains(resp_prof_get, 'id_meritat_manual')
        self.client.post(reverse('dashboard_profe'), {
            'alumnes': [self.alumne.pk],
            'data': today.isoformat(),
            'hora_inici': '21:00',
            'durada_minuts': 60,
            'import_manual': '99.00',
            'meritat_manual': '88.00',
        })
        classe_no_admin = Classe.objects.get(professor=self.prof, hora_inici=datetime.time(21, 0))
        self.assertIsNone(classe_no_admin.import_manual)
        self.assertIsNone(classe_no_admin.meritat_manual)
        self.assertEqual(classe_no_admin.cost_professor, 12.0)

        Professor.objects.create(user=self.admin_user, nom="Admin", cognoms="Super", es_admin=True)
        self.client.force_login(self.admin_user)
        resp_admin_get = self.client.get(reverse('dashboard_profe'))
        self.assertContains(resp_admin_get, 'id_import_manual')
        self.assertContains(resp_admin_get, 'id_meritat_manual')
        self.assertContains(resp_admin_get, 'wrap_meritat_manual')
        self.client.post(reverse('dashboard_profe'), {
            'alumnes': [self.alumne.pk],
            'data': today.isoformat(),
            'hora_inici': '22:00',
            'durada_minuts': 60,
            'import_manual': '27.50',
            'meritat_manual': '19.00',
        })
        classe_manual = Classe.objects.get(professor=self.admin_user.professor_profile, hora_inici=datetime.time(22, 0))
        self.assertEqual(classe_manual.import_alumnes, 27.5)
        self.assertEqual(classe_manual.cost_professor, 19.0)


@override_settings(ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'])
class AdminClassesPanelTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser(username="admin_cls", password="pw", email="admin@example.com")
        self.user_p1 = User.objects.create_user(username="cls_p1", password="pw")
        self.prof1 = Professor.objects.create(user=self.user_p1, nom="Carla", cognoms="Rius", preu_1_alumne=Decimal("12.00"))
        self.user_p2 = User.objects.create_user(username="cls_p2", password="pw")
        self.prof2 = Professor.objects.create(user=self.user_p2, nom="Oriol", cognoms="Serra", preu_1_alumne=Decimal("15.00"))

        self.a1 = Alumne.objects.create(nom="Arnau", cognoms="Giner", curs="1ESO")
        self.a2 = Alumne.objects.create(nom="Berta", cognoms="Pons", curs="2ESO")

        self.c1 = Classe.objects.create(data=datetime.date(2026, 12, 1), hora_inici=datetime.time(16, 0), durada_minuts=60, professor=self.prof1, comentaris="Mates")
        self.c1.alumnes.add(self.a1)
        self.c2 = Classe.objects.create(data=datetime.date(2026, 12, 2), hora_inici=datetime.time(17, 0), durada_minuts=90, professor=self.prof2, comentaris="Física")
        self.c2.alumnes.add(self.a2)

    def test_non_admin_cannot_access_admin_classes(self):
        self.client.force_login(self.user_p1)
        resp = self.client.get(reverse('admin_classes'))
        self.assertRedirects(resp, reverse('home'))

    def test_admin_can_view_and_filter_all_classes_by_professor_and_alumne(self):
        self.client.force_login(self.admin_user)

        # Sense filtre: totes 2 classes (2.5h, 12 + 22.5 = 34.50€)
        resp_all = self.client.get(reverse('admin_classes'))
        self.assertEqual(resp_all.status_code, 200)
        self.assertEqual(resp_all.context['total_classes'], 2)
        self.assertEqual(resp_all.context['total_hores'], Decimal('2.50'))
        self.assertEqual(resp_all.context['total_cost'], Decimal('34.50'))
        self.assertContains(resp_all, "Carla Rius")
        self.assertContains(resp_all, "Oriol Serra")

        # Filtre per professor
        resp_prof = self.client.get(reverse('admin_classes') + f'?professor={self.prof1.pk}')
        self.assertEqual(resp_prof.context['total_classes'], 1)
        self.assertEqual(resp_prof.context['total_cost'], Decimal('12.00'))
        self.assertContains(resp_prof, "Arnau Giner")
        self.assertNotContains(resp_prof, "Física")

        # Filtre per alumne
        resp_alum = self.client.get(reverse('admin_classes') + f'?alumne={self.a2.pk}')
        self.assertEqual(resp_alum.context['total_classes'], 1)
        self.assertEqual(resp_alum.context['total_hores'], Decimal('1.50'))
        self.assertContains(resp_alum, "Oriol Serra")
        self.assertNotContains(resp_alum, "Mates")


@override_settings(ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'])
class AdminProfesPanelTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser(username="admin_pr", password="pw", email="admin@example.com")
        self.user_p1 = User.objects.create_user(username="pr_p1", password="pw", email="old@example.com")
        self.prof1 = Professor.objects.create(user=self.user_p1, nom="Laura", cognoms="Vidal", email="old@example.com")

    def test_non_admin_cannot_access_admin_profes(self):
        self.client.force_login(self.user_p1)
        self.assertRedirects(self.client.get(reverse('admin_profes')), reverse('home'))
        self.assertRedirects(self.client.get(reverse('editar_profe', args=[self.prof1.pk])), reverse('home'))

    def test_admin_can_list_and_edit_professor_without_password_and_logs_change(self):
        self.client.force_login(self.admin_user)
        resp_list = self.client.get(reverse('admin_profes') + '?q=Laura')
        self.assertEqual(resp_list.status_code, 200)
        self.assertContains(resp_list, "Laura Vidal")

        edit_url = reverse('editar_profe', args=[self.prof1.pk])
        resp_get = self.client.get(edit_url)
        self.assertEqual(resp_get.status_code, 200)
        self.assertNotIn('password', resp_get.context['form'].fields)

        resp_post = self.client.post(edit_url, {
            'nom': 'Laura',
            'cognoms': 'Vidal Pons',
            'email': 'nou@example.com',
            'telefon': '611222333',
            'adreca': 'Carrer Nou 10',
            'preu_1_alumne': '14.00',
            'preu_2_alumnes': '18.00',
            'preu_3_alumnes': '22.00',
            'preu_4_alumnes': '26.00',
            'preu_5_mes_alumnes': '28.00',
        })
        self.assertRedirects(resp_post, reverse('admin_profes'))

        self.prof1.refresh_from_db()
        self.user_p1.refresh_from_db()
        self.assertEqual(self.prof1.email, 'nou@example.com')
        self.assertEqual(self.user_p1.email, 'nou@example.com')
        self.assertEqual(self.prof1.preu_1_alumne, Decimal('14.00'))

        log = RegistreCanvi.objects.get(model_nom='Professor', objecte_id=self.prof1.pk, accio='EDITAT')
        self.assertEqual(log.usuari, self.admin_user)
        self.assertEqual(log.valors_anteriors['email'], 'old@example.com')
        self.assertEqual(log.valors_nous['email'], 'nou@example.com')
