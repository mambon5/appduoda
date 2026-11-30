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
from gestio.models import Materia, Alumne, Professor, Classe, PagamentAlumne, PagamentProfessor
from gestio.forms import ClasseForm, PagamentAlumneForm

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
        self.assertContains(home_resp, reverse('pagament_pares'))
        self.assertContains(home_resp, reverse('dashboard_profe'))

        for url_name in ['dashboard_profe', 'registro_alumne', 'pagament_pares']:
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200)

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
