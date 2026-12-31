from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse
from django.conf import settings
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import send_mail
from django.db.models import Sum, Min, Value, DateField, QuerySet, Q
from django.db.models.functions import Coalesce
from .models import (
    NivellEducatiu, TarifaProfessor, Professor, Classe, Alumne, PagamentAlumne, PagamentProfessor, DespesaNegoci, Materia,
    RegistreCanvi, snapshot_object, registrar_canvi
)
from .forms import (
    ProfessorRegistrationForm, ProfessorEditForm, NivellEducatiuForm, ClasseForm, PagamentAlumneForm, PagamentProfessorForm,
    DespesaNegociForm, AlumneRegistrationForm, AlumneEditForm, EmailVerificationForm
)
from .pdf_utils import generar_liquidacio_pdf, generar_classes_pdf, generar_ingressos_pdf
from django.contrib.auth.models import User
from decimal import Decimal
from datetime import date
from collections import defaultdict
import calendar
import json
import os
import random

class RememberMeLoginView(auth_views.LoginView):
    """Vista de login que guarda la sessió al dispositiu quan 'remember_me' està marcat."""
    template_name = 'gestio/login.html'

    def form_valid(self, form):
        response = super().form_valid(form)
        if self.request.POST.get('remember_me'):
            self.request.session.set_expiry(settings.SESSION_COOKIE_AGE)
        else:
            self.request.session.set_expiry(0)
        return response

def home(request):
    return render(request, 'gestio/home.html')

def serialize_data(cleaned_data):
    serialized = {}
    for k, v in cleaned_data.items():
        if isinstance(v, Decimal):
            serialized[k] = str(v)
        elif isinstance(v, date):
            serialized[k] = v.isoformat()
        elif isinstance(v, QuerySet) or (hasattr(v, '__iter__') and not isinstance(v, (str, bytes, dict))):
            serialized[k] = [item.pk if hasattr(item, 'pk') else item for item in v]
        else:
            serialized[k] = v
    return serialized

def send_verification_email(email, code):
    subject = "Codi de verificació per al registre - Duoda"
    message = f"El teu codi de verificació és: {code}"
    send_mail(subject, message, None, [email], fail_silently=False)

def registro_profe_view(request):
    if request.method == 'POST':
        form = ProfessorRegistrationForm(request.POST)
        if form.is_valid():
            code = str(random.randint(100000, 999999))
            request.session['registration_data'] = serialize_data(form.cleaned_data)
            request.session['verification_code'] = code
            request.session['registration_type'] = 'profe'
            
            try:
                send_verification_email(form.cleaned_data['email'], code)
                messages.info(request, "T'hem enviat un correu amb el codi de verificació.")
                return redirect('verify_email')
            except Exception as e:
                # Si falla l'enviament per configuració SMTP local, mostrem avís o procedim
                messages.error(request, f"Error enviant el correu electrònic: {e}")
    else:
        form = ProfessorRegistrationForm()
    return render(request, 'gestio/registro_profe.html', {'form': form})

@login_required
def registro_alumne_view(request):
    if request.method == 'POST':
        form = AlumneRegistrationForm(request.POST)
        if form.is_valid():
            code = str(random.randint(100000, 999999))
            request.session['registration_data'] = serialize_data(form.cleaned_data)
            request.session['verification_code'] = code
            request.session['registration_type'] = 'alumne'
            
            email_desti = form.cleaned_data.get('email_pare') or form.cleaned_data.get('email')
            if email_desti:
                try:
                    send_verification_email(email_desti, code)
                    messages.info(request, "T'hem enviat un correu amb el codi de verificació al email del pare/mare.")
                    return redirect('verify_email')
                except Exception as e:
                    messages.error(request, f"Error enviant el correu electrònic: {e}")
            else:
                # Si no s'ha introduït correu, es crea directament
                alumne = form.save()
                messages.success(request, f"Alumne {alumne.nom} registrat correctament!")
                return redirect('home')
    else:
        form = AlumneRegistrationForm()
    return render(request, 'gestio/registro_alumne.html', {'form': form})

def verify_email_view(request):
    registration_data = request.session.get('registration_data')
    verification_code = request.session.get('verification_code')
    registration_type = request.session.get('registration_type')

    if not registration_data or not verification_code or not registration_type:
        messages.error(request, "Sessió de registre caducada o invàlida.")
        return redirect('home')

    if registration_type == 'alumne' and not request.user.is_authenticated:
        return redirect('login')

    if request.method == 'POST':
        form = EmailVerificationForm(request.POST)
        if form.is_valid():
            if form.cleaned_data['code'] == verification_code:
                if registration_type == 'profe':
                    user = User.objects.create_user(
                        username=registration_data['username'],
                        password=registration_data['password'],
                        email=registration_data.get('email', '')
                    )
                    professor = Professor.objects.create(
                        user=user,
                        nom=registration_data['nom'],
                        cognoms=registration_data['cognoms'],
                        email=registration_data.get('email', ''),
                        telefon=registration_data.get('telefon', ''),
                        adreca=registration_data.get('adreca', ''),
                    )
                    if registration_data.get('materies'):
                        professor.materies.set(registration_data['materies'])

                    login(request, user)
                    messages.success(request, "Registre de professor completat amb èxit!")
                    del request.session['registration_data']
                    del request.session['verification_code']
                    del request.session['registration_type']
                    return redirect('dashboard_profe')
                
                elif registration_type == 'alumne':
                    alumne = Alumne.objects.create(
                        nom=registration_data['nom'],
                        cognoms=registration_data['cognoms'],
                        curs=registration_data.get('curs', 'ESO'),
                        telefon=registration_data.get('telefon', ''),
                        nom_pare=registration_data.get('nom_pare', ''),
                        telefon_pare=registration_data.get('telefon_pare', ''),
                        email_pare=registration_data.get('email_pare', ''),
                        adreca=registration_data.get('adreca', ''),
                        nom_centre=registration_data.get('nom_centre', '')
                    )
                    if registration_data.get('materies'):
                        alumne.materies.set(registration_data['materies'])

                    messages.success(request, "Alumne registrat correctament!")
                    del request.session['registration_data']
                    del request.session['verification_code']
                    del request.session['registration_type']
                    return redirect('home')
            else:
                messages.error(request, "Codi incorrecte.")
    else:
        form = EmailVerificationForm()
        
    return render(request, 'gestio/verify_email.html', {'form': form})

MESOS_CA = {
    1: 'Gener', 2: 'Febrer', 3: 'Març', 4: 'Abril',
    5: 'Maig', 6: 'Juny', 7: 'Juliol', 8: 'Agost',
    9: 'Setembre', 10: 'Octubre', 11: 'Novembre', 12: 'Desembre',
}


def _month_key(d):
    return d.strftime('%Y-%m')


def _month_label(k):
    y, m = map(int, k.split('-'))
    return f"{MESOS_CA[m]} {y}"


def _week_key(d):
    iso = d.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def _week_label(k):
    y, w = map(int, k.split('-W'))
    d_ini = date.fromisocalendar(y, w, 1)
    d_fi = date.fromisocalendar(y, w, 7)
    d_ref = date.fromisocalendar(y, w, 4)
    ordinal = f"{(d_ref.day - 1) // 7 + 1}a"
    return f"{ordinal} {MESOS_CA[d_ref.month]} {d_ref.year} ({d_ini:%d/%m} - {d_fi:%d/%m})"


def _group_professor_by_period(classes, pagaments_rebuts, key_fn, label_fn):
    """Agrupa classes, hores, diners meritats i salaris pagats d'un professor per període."""
    buckets = defaultdict(lambda: {
        'num_classes': 0,
        'hores': Decimal('0.00'),
        'meritat': Decimal('0.00'),
        'pagat': Decimal('0.00'),
    })
    for c in classes:
        b = buckets[key_fn(c.data)]
        b['num_classes'] += 1
        b['hores'] += Decimal(c.durada_minuts) / Decimal('60')
        b['meritat'] += Decimal(str(c.cost_professor))
    for pp in pagaments_rebuts:
        buckets[key_fn(pp.data)]['pagat'] += pp.import_pagat

    return [
        {
            'key': key,
            'label': label_fn(key),
            'num_classes': buckets[key]['num_classes'],
            'hores': buckets[key]['hores'].quantize(Decimal('0.01')),
            'meritat': buckets[key]['meritat'],
            'pagat': buckets[key]['pagat'],
        }
        for key in sorted(buckets.keys(), reverse=True)
    ]


@login_required
def dashboard_profe_view(request):
    try:
        professor = request.user.professor_profile
    except Professor.DoesNotExist:
        if request.user.is_superuser or request.user.username == os.getenv('Django_Admin'):
            professor, _ = Professor.objects.get_or_create(
                user=request.user,
                defaults={
                    'nom': request.user.first_name or request.user.username,
                    'cognoms': request.user.last_name or 'Admin',
                    'email': request.user.email or '',
                },
            )
        else:
            messages.error(request, "L'usuari no té un perfil de professor vinculat.")
            return redirect('home')

    if request.method == 'POST':
        form = ClasseForm(request.POST)
        if not request.user.is_staff:
            form.fields.pop('import_manual', None)
            form.fields.pop('meritat_manual', None)
        if form.is_valid():
            classe = form.save(commit=False)
            classe.professor = professor
            classe.save()
            form.save_m2m()
            messages.success(request, f"Classe registrada correctament. Cobrament calculat: {classe.cost_professor}€ ({classe.alumnes.count()} alumnes).")
            return redirect('dashboard_profe')
    else:
        form = ClasseForm()
        if not request.user.is_staff:
            form.fields.pop('import_manual', None)
            form.fields.pop('meritat_manual', None)

    mes_sel = request.GET.get('mes', '').strip()
    if not (len(mes_sel) == 7 and mes_sel[4] == '-' and mes_sel[:4].isdigit() and mes_sel[5:7].isdigit()):
        mes_sel = date.today().strftime('%Y-%m')

    try:
        mesos_limit = max(2, int(request.GET.get('mesos_limit', 2)))
    except (TypeError, ValueError):
        mesos_limit = 2

    try:
        classes_limit = max(10, int(request.GET.get('classes_limit', 10)))
    except (TypeError, ValueError):
        classes_limit = 10

    today = date.today()
    y_cut, m_cut = today.year, today.month - (mesos_limit - 1)
    while m_cut <= 0:
        m_cut += 12
        y_cut -= 1
    cutoff_date = date(y_cut, m_cut, 1)

    classes = Classe.objects.filter(professor=professor, data__gte=cutoff_date).prefetch_related('alumnes').select_related('materia').order_by('-data', '-hora_inici')
    classes_list = list(classes)
    pagaments_rebuts = list(PagamentProfessor.objects.filter(professor=professor, data__gte=cutoff_date).order_by('-data', '-id'))

    has_more_mesos = (
        Classe.objects.filter(professor=professor, data__lt=cutoff_date).exists()
        or PagamentProfessor.objects.filter(professor=professor, data__lt=cutoff_date).exists()
    )

    total_hores = sum((Decimal(c.durada_minuts) / Decimal('60') for c in classes_list), Decimal('0.00')).quantize(Decimal('0.01'))
    total_meritat = sum((Decimal(str(c.cost_professor)) for c in classes_list), Decimal('0.00'))
    total_pagat = sum((p.import_pagat for p in pagaments_rebuts), Decimal('0.00'))

    resum_mensual = _group_professor_by_period(classes_list, pagaments_rebuts, _month_key, _month_label)

    classes_mes = [c for c in classes_list if _month_key(c.data) == mes_sel]
    pagaments_mes = [pp for pp in pagaments_rebuts if _month_key(pp.data) == mes_sel]
    resum_setmanal_mes = _group_professor_by_period(classes_mes, pagaments_mes, _week_key, _week_label)
    classes_visibles = classes_mes[:classes_limit]
    has_more_classes = len(classes_mes) > classes_limit

    alumne_nivell_json = json.dumps({
        str(a.id): (a.nivell_educatiu.id if a.nivell_educatiu else None)
        for a in Alumne.objects.filter(actiu=True).select_related('nivell_educatiu_fk')
    })
    tarifes_json = {}
    for n in NivellEducatiu.objects.all():
        tarifes_json[str(n.id)] = {
            'ordre': n.ordre,
            '1': float(professor.get_preu_hora(1, nivell=n)),
            '2': float(professor.get_preu_hora(2, nivell=n)),
            '3': float(professor.get_preu_hora(3, nivell=n)),
            '4': float(professor.get_preu_hora(4, nivell=n)),
            '5': float(professor.get_preu_hora(5, nivell=n)),
        }
    tarifes_json['default'] = {
        'ordre': 0,
        '1': float(professor.preu_1_alumne),
        '2': float(professor.preu_2_alumnes),
        '3': float(professor.preu_3_alumnes),
        '4': float(professor.preu_4_alumnes),
        '5': float(professor.preu_5_mes_alumnes),
    }

    return render(request, 'gestio/dashboard_profe.html', {
        'form': form,
        'professor': professor,
        'alumne_nivell_json': alumne_nivell_json,
        'tarifes_json': json.dumps(tarifes_json),
        'classes': classes,
        'total_classes_count': len(classes_list),
        'classes_visibles': classes_visibles,
        'total_classes_mes': len(classes_mes),
        'classes_limit': classes_limit,
        'has_more_classes': has_more_classes,
        'mes_sel': mes_sel,
        'mes_sel_label': _month_label(mes_sel),
        'mesos_limit': mesos_limit,
        'has_more_mesos': has_more_mesos,
        'pagaments_rebuts': pagaments_rebuts,
        'total_hores': total_hores,
        'total_meritat': total_meritat,
        'total_pagat': total_pagat,
        'pendent_cobrar': total_meritat - total_pagat,
        'resum_mensual': resum_mensual,
        'resum_setmanal': resum_setmanal_mes,
    })

def _group_items_by_period(items, key_fn, label_fn, has_hores=False):
    buckets = defaultdict(lambda: {'count': 0, 'import_total': Decimal('0.00'), 'hores': Decimal('0.00')})
    for item in items:
        b = buckets[key_fn(item.data)]
        b['count'] += 1
        b['import_total'] += item.import_pagat
        if has_hores:
            b['hores'] += item.hores_pagades
    return [
        {
            'key': key,
            'label': label_fn(key),
            'count': buckets[key]['count'],
            'import_total': buckets[key]['import_total'],
            'hores': buckets[key]['hores'],
        }
        for key in sorted(buckets.keys(), reverse=True)
    ]


@login_required
def pagament_pares_view(request):
    if not request.user.is_staff:
        messages.error(request, "Només els administradors poden registrar pagaments.")
        return redirect('home')

    if request.method == 'POST':
        form = PagamentAlumneForm(request.POST)
        if form.is_valid():
            pagament = form.save(commit=False)
            if not pagament.recaudador:
                pagament.recaudador = request.user
            pagament.save()
            form.save_m2m()
            alumnes_noms = ", ".join([a.nom for a in pagament.alumnes.all()])
            messages.success(request, f"Gràcies! Pagament de {pagament.import_pagat}€ ({pagament.hores_pagades}h) registrat correctament per a: {alumnes_noms}.")
            return redirect('pagament_pares')
    else:
        form = PagamentAlumneForm(initial={'recaudador': request.user})

    mes_sel = request.GET.get('mes', '').strip()
    if not (len(mes_sel) == 7 and mes_sel[4] == '-' and mes_sel[:4].isdigit() and mes_sel[5:7].isdigit()):
        mes_sel = date.today().strftime('%Y-%m')

    try:
        mesos_limit = max(2, int(request.GET.get('mesos_limit', 2)))
    except (TypeError, ValueError):
        mesos_limit = 2

    today = date.today()
    y_cut, m_cut = today.year, today.month - (mesos_limit - 1)
    while m_cut <= 0:
        m_cut += 12
        y_cut -= 1
    cutoff_date = date(y_cut, m_cut, 1)

    recaudador_id = request.GET.get('recaudador', '').strip()
    alumne_ids = [aid.strip() for aid in request.GET.getlist('alumne') if aid.strip().isdigit()]

    qs = PagamentAlumne.objects.prefetch_related('alumnes').select_related(
        'recaudador', 'recaudador__professor_profile'
    ).order_by('-data', '-id')
    if recaudador_id.isdigit():
        qs = qs.filter(recaudador_id=int(recaudador_id))
    if alumne_ids:
        qs = qs.filter(alumnes__id__in=[int(aid) for aid in alumne_ids]).distinct()

    has_more_mesos = qs.filter(data__lt=cutoff_date).exists()
    pagaments_list = list(qs.filter(data__gte=cutoff_date))

    buckets = defaultdict(lambda: {'count': 0, 'import_total': Decimal('0.00'), 'hores': Decimal('0.00')})
    for p in pagaments_list:
        b = buckets[_month_key(p.data)]
        b['count'] += 1
        b['import_total'] += p.import_pagat
        b['hores'] += p.hores_pagades

    resum_mensual = [
        {
            'key': key,
            'label': _month_label(key),
            'count': buckets[key]['count'],
            'hores': buckets[key]['hores'],
            'import_total': buckets[key]['import_total'],
        }
        for key in sorted(buckets.keys(), reverse=True)
    ]

    pagaments_mes = [p for p in pagaments_list if _month_key(p.data) == mes_sel]
    resum_setmanal_mes = _group_items_by_period(pagaments_mes, _week_key, _week_label, has_hores=True)

    return render(request, 'gestio/pagament_pares.html', {
        'form': form,
        'pagaments': pagaments_mes,
        'resum_mensual': resum_mensual,
        'resum_setmanal_mes': resum_setmanal_mes,
        'has_more_mesos': has_more_mesos,
        'mesos_limit': mesos_limit,
        'mes_sel': mes_sel,
        'mes_sel_label': _month_label(mes_sel),
        'recaudadors': User.objects.filter(is_active=True).select_related('professor_profile').order_by('username'),
        'alumnes': Alumne.objects.filter(actiu=True).order_by('nom', 'cognoms'),
        'recaudador_sel': recaudador_id,
        'alumne_sels': alumne_ids,
        'alumne_query': "&".join(f"alumne={aid}" for aid in alumne_ids),
    })


@login_required
def ingressos_view(request):
    if not request.user.is_staff:
        messages.error(request, "Només els administradors poden veure els ingressos.")
        return redirect('home')

    mes_sel = request.GET.get('mes', '').strip()
    if not (len(mes_sel) == 7 and mes_sel[4] == '-' and mes_sel[:4].isdigit() and mes_sel[5:7].isdigit()):
        mes_sel = date.today().strftime('%Y-%m')

    try:
        mesos_limit = max(6, int(request.GET.get('mesos_limit', 6)))
    except (TypeError, ValueError):
        mesos_limit = 6

    try:
        ingressos_limit = max(10, int(request.GET.get('ingressos_limit', 10)))
    except (TypeError, ValueError):
        ingressos_limit = 10

    recaudador_id = request.GET.get('recaudador', '').strip()
    alumne_id = request.GET.get('alumne', '').strip()

    qs = PagamentAlumne.objects.prefetch_related('alumnes').select_related(
        'recaudador', 'recaudador__professor_profile'
    ).order_by('-data', '-id')

    if recaudador_id.isdigit():
        qs = qs.filter(recaudador_id=int(recaudador_id))
    if alumne_id.isdigit():
        qs = qs.filter(alumnes__id=int(alumne_id)).distinct()

    ingressos_list = list(qs)

    buckets = defaultdict(lambda: {'count': 0, 'import_total': Decimal('0.00'), 'hores': Decimal('0.00')})
    for p in ingressos_list:
        b = buckets[_month_key(p.data)]
        b['count'] += 1
        b['import_total'] += p.import_pagat
        b['hores'] += p.hores_pagades

    resum_mensual_all = [
        {
            'key': key,
            'label': _month_label(key),
            'count': buckets[key]['count'],
            'import_total': buckets[key]['import_total'],
            'hores': buckets[key]['hores'],
        }
        for key in sorted(buckets.keys(), reverse=True)
    ]
    resum_mensual = resum_mensual_all[:mesos_limit]
    has_more_mesos = len(resum_mensual_all) > mesos_limit

    ingressos_mes = [p for p in ingressos_list if _month_key(p.data) == mes_sel]
    resum_setmanal_mes = _group_items_by_period(ingressos_mes, _week_key, _week_label, has_hores=True)
    ingressos_visibles = ingressos_mes[:ingressos_limit]
    has_more_ingressos = len(ingressos_mes) > ingressos_limit

    recaudadors = User.objects.filter(is_active=True).select_related('professor_profile').order_by('username')
    alumnes = Alumne.objects.filter(actiu=True).order_by('nom', 'cognoms')

    return render(request, 'gestio/ingressos.html', {
        'resum_mensual': resum_mensual,
        'resum_setmanal_mes': resum_setmanal_mes,
        'has_more_mesos': has_more_mesos,
        'mesos_limit': mesos_limit,
        'mes_sel': mes_sel,
        'mes_sel_label': _month_label(mes_sel),
        'ingressos_visibles': ingressos_visibles,
        'total_ingressos_mes': len(ingressos_mes),
        'total_import_mes': sum((p.import_pagat for p in ingressos_mes), Decimal('0.00')),
        'ingressos_limit': ingressos_limit,
        'has_more_ingressos': has_more_ingressos,
        'recaudadors': recaudadors,
        'alumnes': alumnes,
        'recaudador_sel': recaudador_id,
        'alumne_sel': alumne_id,
    })


def _get_filtered_ingressos(request):
    recaudador_id = request.GET.get('recaudador', '').strip()
    alumne_id = request.GET.get('alumne', '').strip()
    qs = PagamentAlumne.objects.prefetch_related('alumnes').select_related(
        'recaudador', 'recaudador__professor_profile'
    ).order_by('-data', '-id')
    if recaudador_id.isdigit():
        qs = qs.filter(recaudador_id=int(recaudador_id))
    if alumne_id.isdigit():
        qs = qs.filter(alumnes__id=int(alumne_id)).distinct()
    ingressos_list = list(qs)

    buckets = defaultdict(lambda: {'count': 0, 'import_total': Decimal('0.00'), 'hores': Decimal('0.00')})
    for p in ingressos_list:
        b = buckets[_month_key(p.data)]
        b['count'] += 1
        b['import_total'] += p.import_pagat
        b['hores'] += p.hores_pagades

    resum = [
        {
            'key': key,
            'label': _month_label(key),
            'count': buckets[key]['count'],
            'import_total': buckets[key]['import_total'],
            'hores': buckets[key]['hores'],
        }
        for key in sorted(buckets.keys(), reverse=True)
    ]
    return ingressos_list, resum


@login_required
def ingressos_export_view(request, fmt):
    if not request.user.is_staff:
        messages.error(request, "No tens permís.")
        return redirect('home')
    ingressos_list, resum = _get_filtered_ingressos(request)
    if fmt == 'pdf':
        pdf_bytes = generar_ingressos_pdf(resum, ingressos_list)
        resp = HttpResponse(pdf_bytes, content_type='application/pdf')
        resp['Content-Disposition'] = 'attachment; filename="ingressos.pdf"'
        return resp
    if fmt == 'tsv':
        lines = ["RESUM MENSUAL", "Mes\tPagaments\tHores\tTotal Ingressat (€)"]
        for r in resum:
            lines.append(f"{r['label']}\t{r['count']}\t{r['hores']:.2f}\t{r['import_total']:.2f}")
        lines += ["", "TOTAL D'INGRESSOS", "Data\tRecaudador\tAlumne(s)\tHores\tMètode\tImport (€)\tConcepte"]
        for p in ingressos_list:
            alumnes_txt = ", ".join(f"{a.nom} {a.cognoms}" for a in p.alumnes.all())
            rec = p.recaudador.username if p.recaudador else "-"
            if p.recaudador and getattr(p.recaudador, 'professor_profile', None):
                prof = p.recaudador.professor_profile
                rec = f"{prof.nom} {prof.cognoms}"
            lines.append(f"{p.data:%Y-%m-%d}\t{rec}\t{alumnes_txt}\t{p.hores_pagades:.2f}\t{p.metode_pagament}\t{p.import_pagat:.2f}\t{p.concepte or ''}")
        resp = HttpResponse("\n".join(lines), content_type='text/tab-separated-values; charset=utf-8')
        resp['Content-Disposition'] = 'attachment; filename="ingressos.tsv"'
        return resp
    return redirect('ingressos')


def _get_filtered_classes(request, cutoff_date=None):
    professor_id = request.GET.get('professor', '').strip()
    alumne_ids = [aid.strip() for aid in request.GET.getlist('alumne') if aid.strip().isdigit()]
    qs = Classe.objects.select_related('professor', 'materia').prefetch_related('alumnes').order_by('-data', '-hora_inici')
    if professor_id.isdigit():
        qs = qs.filter(professor_id=int(professor_id))
    if alumne_ids:
        qs = qs.filter(alumnes__id__in=[int(aid) for aid in alumne_ids]).distinct()

    has_more_mesos = qs.filter(data__lt=cutoff_date).exists() if cutoff_date else False
    if cutoff_date:
        qs = qs.filter(data__gte=cutoff_date)
    classes_list = list(qs)

    buckets = defaultdict(lambda: {'count': 0, 'hores': Decimal('0.00'), 'meritat': Decimal('0.00'), 'generat': Decimal('0.00')})
    for c in classes_list:
        b = buckets[_month_key(c.data)]
        b['count'] += 1
        b['hores'] += Decimal(c.durada_minuts) / Decimal('60')
        b['meritat'] += Decimal(str(c.cost_professor))
        b['generat'] += Decimal(str(c.import_alumnes))

    resum = [
        {
            'key': key,
            'label': _month_label(key),
            'count': buckets[key]['count'],
            'hores': buckets[key]['hores'].quantize(Decimal('0.01')),
            'meritat': buckets[key]['meritat'],
            'generat': buckets[key]['generat'],
        }
        for key in sorted(buckets.keys(), reverse=True)
    ]
    return classes_list, resum, professor_id, alumne_ids, has_more_mesos


@login_required
def classes_llista_view(request):
    if not request.user.is_staff:
        messages.error(request, "Només els administradors poden veure totes les classes.")
        return redirect('home')

    mes_sel = request.GET.get('mes', '').strip()
    if not (len(mes_sel) == 7 and mes_sel[4] == '-' and mes_sel[:4].isdigit() and mes_sel[5:7].isdigit()):
        mes_sel = date.today().strftime('%Y-%m')

    try:
        mesos_limit = max(2, int(request.GET.get('mesos_limit', 2)))
    except (TypeError, ValueError):
        mesos_limit = 2

    try:
        classes_limit = max(10, int(request.GET.get('classes_limit', 10)))
    except (TypeError, ValueError):
        classes_limit = 10

    today = date.today()
    y_cut, m_cut = today.year, today.month - (mesos_limit - 1)
    while m_cut <= 0:
        m_cut += 12
        y_cut -= 1
    cutoff_date = date(y_cut, m_cut, 1)

    classes_list, resum_mensual, professor_id, alumne_ids, has_more_mesos = _get_filtered_classes(request, cutoff_date=cutoff_date)

    # Total pagat per alumne(s) per mes per al resum mensual (només dins cutoff_date)
    pag_qs = PagamentAlumne.objects.filter(data__gte=cutoff_date)
    if alumne_ids:
        pag_qs = pag_qs.filter(alumnes__id__in=[int(aid) for aid in alumne_ids]).distinct()
    pagat_per_mes = defaultdict(lambda: Decimal('0.00'))
    for p in pag_qs:
        pagat_per_mes[_month_key(p.data)] += p.import_pagat

    for r in resum_mensual:
        r['pagat_alumne'] = pagat_per_mes[r['key']]

    classes_mes = [c for c in classes_list if _month_key(c.data) == mes_sel]
    classes_visibles = classes_mes[:classes_limit]
    has_more_classes = len(classes_mes) > classes_limit

    week_buckets = defaultdict(lambda: {'count': 0, 'hores': Decimal('0.00'), 'meritat': Decimal('0.00'), 'generat': Decimal('0.00')})
    for c in classes_mes:
        wb = week_buckets[_week_key(c.data)]
        wb['count'] += 1
        wb['hores'] += Decimal(c.durada_minuts) / Decimal('60')
        wb['meritat'] += Decimal(str(c.cost_professor))
        wb['generat'] += Decimal(str(c.import_alumnes))
    resum_setmanal_mes = [
        {
            'key': key,
            'label': _week_label(key),
            'count': week_buckets[key]['count'],
            'hores': week_buckets[key]['hores'].quantize(Decimal('0.01')),
            'meritat': week_buckets[key]['meritat'],
            'generat': week_buckets[key]['generat'],
        }
        for key in sorted(week_buckets.keys(), reverse=True)
    ]

    alumne_query = "&".join(f"alumne={aid}" for aid in alumne_ids)

    return render(request, 'gestio/classes_llista.html', {
        'resum_mensual': resum_mensual,
        'resum_setmanal_mes': resum_setmanal_mes,
        'has_more_mesos': has_more_mesos,
        'mesos_limit': mesos_limit,
        'mes_sel': mes_sel,
        'mes_sel_label': _month_label(mes_sel),
        'classes_visibles': classes_visibles,
        'total_classes_mes': len(classes_mes),
        'total_hores_mes': sum((Decimal(c.durada_minuts) / Decimal('60') for c in classes_mes), Decimal('0.00')).quantize(Decimal('0.01')),
        'total_meritat_mes': sum((Decimal(str(c.cost_professor)) for c in classes_mes), Decimal('0.00')),
        'total_generat_mes': sum((Decimal(str(c.import_alumnes)) for c in classes_mes), Decimal('0.00')),
        'classes_limit': classes_limit,
        'has_more_classes': has_more_classes,
        'professors': Professor.objects.order_by('nom', 'cognoms'),
        'alumnes': Alumne.objects.filter(actiu=True).order_by('nom', 'cognoms'),
        'professor_sel': professor_id,
        'alumne_sels': alumne_ids,
        'alumne_query': alumne_query,
    })


@login_required
def classes_export_view(request, fmt):
    if not request.user.is_staff:
        messages.error(request, "No tens permís.")
        return redirect('home')
    classes_list, resum, _, _, _ = _get_filtered_classes(request)
    w_buckets = defaultdict(lambda: {'count': 0, 'hores': Decimal('0.00'), 'generat': Decimal('0.00')})
    for c in classes_list:
        b = w_buckets[_week_key(c.data)]
        b['count'] += 1
        b['hores'] += Decimal(c.durada_minuts) / Decimal('60')
        b['generat'] += Decimal(str(c.import_alumnes))
    resum_setmanal = [
        {
            'key': key,
            'label': _week_label(key),
            'count': w_buckets[key]['count'],
            'hores': w_buckets[key]['hores'].quantize(Decimal('0.01')),
            'generat': w_buckets[key]['generat'],
        }
        for key in sorted(w_buckets.keys(), reverse=True)
    ]

    if fmt == 'pdf':
        pdf_bytes = generar_classes_pdf(resum, resum_setmanal, classes_list)
        resp = HttpResponse(pdf_bytes, content_type='application/pdf')
        resp['Content-Disposition'] = 'attachment; filename="classes.pdf"'
        return resp
    if fmt == 'tsv':
        lines = ["RESUM MENSUAL", "Mes\tClasses\tHores\tTotal Generat (€)"]
        for r in resum:
            lines.append(f"{r['label']}\t{r['count']}\t{r['hores']:.2f}\t{r['generat']:.2f}")
        lines += ["", "DESGLOSSAMENT SETMANAL", "Setmana\tClasses\tHores\tTotal Generat (€)"]
        for r in resum_setmanal:
            lines.append(f"{r['label']}\t{r['count']}\t{r['hores']:.2f}\t{r['generat']:.2f}")
        lines += ["", "TOTAL DE CLASSES", "Data\tHora\tProfessor\tAlumne(s)\tDurada (min)\tGenerat (€)\tComentaris"]
        for c in classes_list:
            alumnes_txt = ", ".join(f"{a.nom} {a.cognoms}" for a in c.alumnes.all())
            lines.append(f"{c.data:%Y-%m-%d}\t{c.hora_inici:%H:%M}\t{c.professor}\t{alumnes_txt}\t{c.durada_minuts}\t{c.import_alumnes:.2f}\t{(c.comentaris or '').replace(chr(9), ' ').replace(chr(10), ' ')}")
        resp = HttpResponse("\n".join(lines), content_type='text/tab-separated-values; charset=utf-8')
        resp['Content-Disposition'] = 'attachment; filename="classes.tsv"'
        return resp
    return redirect('classes_llista')


def _save_with_audit(form, user, obj):
    """Guarda l'objecte editat i registra els camps modificats al log."""
    abans = snapshot_object(obj.__class__.objects.get(pk=obj.pk))
    updated = form.save()
    updated.refresh_from_db()
    despres = snapshot_object(updated)
    registrar_canvi(updated, 'EDITAT', user, abans, despres)
    return updated


def _delete_with_audit(obj, user):
    """Registra els valors inicials al log i elimina l'objecte."""
    abans = snapshot_object(obj)
    registrar_canvi(obj, 'ELIMINAT', user, abans)
    obj.delete()


@login_required
def llista_alumnes_view(request):
    q = request.GET.get('q', '').strip()
    alumnes = Alumne.objects.prefetch_related('materies', 'pagaments', 'classes').order_by('-actiu', 'nom', 'cognoms')
    if q:
        alumnes = alumnes.filter(Q(nom__icontains=q) | Q(cognoms__icontains=q) | Q(nom_pare__icontains=q))
    return render(request, 'gestio/llista_alumnes.html', {'alumnes': alumnes, 'q': q})


@login_required
def editar_alumne_view(request, pk):
    alumne = get_object_or_404(Alumne, pk=pk)
    form = AlumneEditForm(request.POST or None, instance=alumne)
    if not request.user.is_staff:
        form.fields.pop('preu_per_hora', None)

    if request.method == 'POST' and form.is_valid():
        _save_with_audit(form, request.user, alumne)
        messages.success(request, f"Dades de l'alumne {alumne.nom} {alumne.cognoms} actualitzades.")
        return redirect('llista_alumnes')

    return render(request, 'gestio/editar_registre.html', {
        'form': form,
        'titol': f"Editar Alumne: {alumne.nom} {alumne.cognoms}",
        'cancel_url': 'llista_alumnes',
    })


@login_required
def editar_classe_view(request, pk):
    classe = get_object_or_404(Classe, pk=pk)
    if not request.user.is_staff and classe.professor.user != request.user:
        messages.error(request, "Només pots editar les classes que has registrat tu.")
        return redirect('dashboard_profe')

    form = ClasseForm(request.POST or None, instance=classe)
    if not request.user.is_staff:
        form.fields.pop('import_manual', None)
        form.fields.pop('meritat_manual', None)
    if request.method == 'POST' and form.is_valid():
        _save_with_audit(form, request.user, classe)
        messages.success(request, "Classe actualitzada correctament.")
        return redirect('dashboard_profe')

    return render(request, 'gestio/editar_registre.html', {
        'form': form,
        'titol': f"Editar Classe ({classe.data.strftime('%d/%m/%Y')})",
        'cancel_url': 'dashboard_profe',
    })


@login_required
def eliminar_classe_view(request, pk):
    classe = get_object_or_404(Classe, pk=pk)
    if not request.user.is_staff and classe.professor.user != request.user:
        messages.error(request, "Només pots eliminar les classes que has registrat tu.")
        return redirect('dashboard_profe')

    if request.method == 'POST':
        _delete_with_audit(classe, request.user)
        messages.success(request, "Classe eliminada. Els valors s'han desat al registre de canvis.")
    return redirect('dashboard_profe')


@login_required
def editar_pagament_view(request, pk):
    if not request.user.is_staff:
        messages.error(request, "Només els administradors poden editar pagaments.")
        return redirect('home')
    pagament = get_object_or_404(PagamentAlumne, pk=pk)

    form = PagamentAlumneForm(request.POST or None, instance=pagament)
    if request.method == 'POST' and form.is_valid():
        _save_with_audit(form, request.user, pagament)
        messages.success(request, "Pagament actualitzat correctament.")
        return redirect('pagament_pares')

    return render(request, 'gestio/pagament_pares.html', {
        'form': form,
        'edit_mode': True,
        'pagament': pagament,
    })


@login_required
def eliminar_pagament_view(request, pk):
    if not request.user.is_staff:
        messages.error(request, "Només els administradors poden eliminar pagaments.")
        return redirect('home')
    pagament = get_object_or_404(PagamentAlumne, pk=pk)

    if request.method == 'POST':
        _delete_with_audit(pagament, request.user)
        messages.success(request, "Pagament eliminat. Els valors s'han desat al registre de canvis.")
    return redirect('pagament_pares')


@login_required
def registre_canvis_view(request):
    model_filtre = request.GET.get('model', '')
    canvis = RegistreCanvi.objects.select_related('usuari').all()
    if model_filtre:
        canvis = canvis.filter(model_nom=model_filtre)
    return render(request, 'gestio/registre_canvis.html', {
        'canvis': canvis[:100],
        'model_filtre': model_filtre,
    })

@login_required
def pagaments_professors_view(request):
    if not request.user.is_staff:
        messages.error(request, "Només els administradors poden registrar pagaments a professors.")
        return redirect('home')

    initial = {}
    if request.GET.get('professor'):
        initial['professor'] = request.GET.get('professor')
    if request.GET.get('import'):
        initial['import_pagat'] = request.GET.get('import')

    if request.method == 'POST':
        form = PagamentProfessorForm(request.POST)
        if form.is_valid():
            pagament = form.save()
            messages.success(
                request,
                f"Salari de {pagament.import_pagat}€ registrat per a Prof. {pagament.professor} ({pagament.data:%d/%m/%Y})."
            )
            return redirect('pagaments_professors')
    else:
        form = PagamentProfessorForm(initial=initial)

    pagaments = PagamentProfessor.objects.select_related('professor').order_by('-data', '-id')[:30]
    return render(request, 'gestio/pagaments_professors.html', {
        'form': form,
        'pagaments': pagaments,
    })


@login_required
def editar_pagament_professor_view(request, pk):
    if not request.user.is_staff:
        messages.error(request, "No tens permís.")
        return redirect('home')

    pagament = get_object_or_404(PagamentProfessor, pk=pk)
    form = PagamentProfessorForm(request.POST or None, instance=pagament)
    if request.method == 'POST' and form.is_valid():
        _save_with_audit(form, request.user, pagament)
        messages.success(request, "Pagament al professor actualitzat correctament.")
        return redirect('pagaments_professors')

    return render(request, 'gestio/editar_registre.html', {
        'form': form,
        'titol': f"Editar Salari Pagat: {pagament.professor}",
        'cancel_url': 'pagaments_professors',
    })


@login_required
def eliminar_pagament_professor_view(request, pk):
    if not request.user.is_staff:
        messages.error(request, "No tens permís.")
        return redirect('home')

    pagament = get_object_or_404(PagamentProfessor, pk=pk)
    if request.method == 'POST':
        _delete_with_audit(pagament, request.user)
        messages.success(request, "Pagament al professor eliminat i registrat a l'historial de canvis.")
    return redirect('pagaments_professors')


@login_required
def despeses_negoci_view(request):
    if not request.user.is_staff:
        messages.error(request, "Només els administradors poden gestionar les despeses del negoci.")
        return redirect('home')

    if request.method == 'POST':
        form = DespesaNegociForm(request.POST)
        if form.is_valid():
            despesa = form.save(commit=False)
            despesa.registrat_per = request.user
            despesa.save()
            messages.success(
                request,
                f"Despesa «{despesa.concepte}» de {despesa.import_pagat}€ registrada ({despesa.data:%d/%m/%Y})."
            )
            return redirect('despeses_negoci')
    else:
        form = DespesaNegociForm()

    despeses = DespesaNegoci.objects.select_related('pagat_per', 'pagat_per__professor_profile').all()
    periodicitat_filtre = request.GET.get('periodicitat', '')
    factura_filtre = request.GET.get('factura', '')
    if periodicitat_filtre in ('PUNTUAL', 'RECURRENT'):
        despeses = despeses.filter(periodicitat=periodicitat_filtre)
    if factura_filtre == 'si':
        despeses = despeses.filter(te_factura=True)
    elif factura_filtre == 'no':
        despeses = despeses.filter(te_factura=False)

    mes_sel = request.GET.get('mes', '').strip()
    if not (len(mes_sel) == 7 and mes_sel[4] == '-' and mes_sel[:4].isdigit() and mes_sel[5:7].isdigit()):
        mes_sel = date.today().strftime('%Y-%m')

    try:
        mesos_limit = max(4, int(request.GET.get('mesos_limit', 4)))
    except (TypeError, ValueError):
        mesos_limit = 4

    try:
        despeses_limit = max(10, int(request.GET.get('despeses_limit', 10)))
    except (TypeError, ValueError):
        despeses_limit = 10

    despeses_list = list(despeses)
    resum_mensual_all = _group_items_by_period(despeses_list, _month_key, _month_label)
    resum_mensual = resum_mensual_all[:mesos_limit]
    has_more_mesos = len(resum_mensual_all) > mesos_limit

    despeses_mes = [d for d in despeses_list if _month_key(d.data) == mes_sel]
    resum_setmanal_mes = _group_items_by_period(despeses_mes, _week_key, _week_label)
    despeses_visibles = despeses_mes[:despeses_limit]
    has_more_despeses = len(despeses_mes) > despeses_limit

    return render(request, 'gestio/despeses_negoci.html', {
        'form': form,
        'despeses': despeses_visibles,
        'resum_mensual': resum_mensual,
        'resum_setmanal_mes': resum_setmanal_mes,
        'has_more_mesos': has_more_mesos,
        'mesos_limit': mesos_limit,
        'despeses_limit': despeses_limit,
        'has_more_despeses': has_more_despeses,
        'total_despeses_mes': len(despeses_mes),
        'total_import_mes': sum((d.import_pagat for d in despeses_mes), Decimal('0.00')),
        'mes_sel': mes_sel,
        'mes_sel_label': _month_label(mes_sel),
        'periodicitat_filtre': periodicitat_filtre,
        'factura_filtre': factura_filtre,
    })


@login_required
def editar_despesa_negoci_view(request, pk):
    if not request.user.is_staff:
        messages.error(request, "No tens permís.")
        return redirect('home')

    despesa = get_object_or_404(DespesaNegoci, pk=pk)
    form = DespesaNegociForm(request.POST or None, instance=despesa)
    if request.method == 'POST' and form.is_valid():
        _save_with_audit(form, request.user, despesa)
        messages.success(request, "Despesa actualitzada correctament.")
        return redirect('despeses_negoci')

    return render(request, 'gestio/editar_registre.html', {
        'form': form,
        'titol': f"Editar Despesa: {despesa.concepte}",
        'cancel_url': 'despeses_negoci',
    })


@login_required
def eliminar_despesa_negoci_view(request, pk):
    if not request.user.is_staff:
        messages.error(request, "No tens permís.")
        return redirect('home')

    despesa = get_object_or_404(DespesaNegoci, pk=pk)
    if request.method == 'POST':
        _delete_with_audit(despesa, request.user)
        messages.success(request, "Despesa eliminada i registrada a l'historial de canvis.")
    return redirect('despeses_negoci')


@login_required
def editar_professor_view(request, pk):
    if not request.user.is_staff:
        messages.error(request, "Només els administradors poden editar professors.")
        return redirect('home')

    prof = get_object_or_404(Professor, pk=pk)
    nivells = list(NivellEducatiu.objects.all())
    tarifes_map = {t.nivell_id: t for t in prof.tarifes.all()}
    form = ProfessorEditForm(request.POST or None, instance=prof)

    if request.method == 'POST' and form.is_valid():
        _save_with_audit(form, request.user, prof)
        for nivell in nivells:
            vals = {}
            for camp in ('preu_1_alumne', 'preu_2_alumnes', 'preu_3_alumnes', 'preu_4_alumnes', 'preu_5_mes_alumnes'):
                raw = request.POST.get(f"nivell_{nivell.id}_{camp}", '').strip()
                if raw:
                    try:
                        vals[camp] = Decimal(raw.replace(',', '.'))
                    except Exception:
                        pass
            if len(vals) == 5:
                TarifaProfessor.objects.update_or_create(
                    professor=prof,
                    nivell=nivell,
                    defaults=vals,
                )
        messages.success(request, f"Tarifes i dades de Prof. {prof} actualitzades.")
        return redirect('admin_profes')

    nivells_tarifes = []
    for n in nivells:
        t = tarifes_map.get(n.id)
        nivells_tarifes.append({
            'nivell': n,
            'preu_1_alumne': t.preu_1_alumne if t else n.preu_1_alumne,
            'preu_2_alumnes': t.preu_2_alumnes if t else n.preu_2_alumnes,
            'preu_3_alumnes': t.preu_3_alumnes if t else n.preu_3_alumnes,
            'preu_4_alumnes': t.preu_4_alumnes if t else n.preu_4_alumnes,
            'preu_5_mes_alumnes': t.preu_5_mes_alumnes if t else n.preu_5_mes_alumnes,
        })

    return render(request, 'gestio/editar_professor.html', {
        'form': form,
        'professor': prof,
        'nivells_tarifes': nivells_tarifes,
    })


@login_required
def nivells_educatius_view(request):
    if not request.user.is_staff:
        messages.error(request, "Només els administradors poden gestionar els nivells educatius.")
        return redirect('home')

    if request.method == 'POST':
        form = NivellEducatiuForm(request.POST)
        if form.is_valid():
            nivell = form.save()
            messages.success(request, f"Nivell educatiu «{nivell.nom}» creat correctament.")
            return redirect('nivells_educatius')
    else:
        form = NivellEducatiuForm()

    return render(request, 'gestio/nivells_educatius.html', {
        'form': form,
        'nivells': NivellEducatiu.objects.all(),
    })


@login_required
def editar_nivell_view(request, pk):
    if not request.user.is_staff:
        messages.error(request, "No tens permís.")
        return redirect('home')

    nivell = get_object_or_404(NivellEducatiu, pk=pk)
    form = NivellEducatiuForm(request.POST or None, instance=nivell)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f"Nivell educatiu «{nivell.nom}» actualitzat.")
        return redirect('nivells_educatius')

    return render(request, 'gestio/editar_registre.html', {
        'form': form,
        'titol': f"Editar Nivell Educatiu: {nivell.nom}",
        'cancel_url': 'nivells_educatius',
    })


@login_required
def eliminar_nivell_view(request, pk):
    if not request.user.is_staff:
        messages.error(request, "No tens permís.")
        return redirect('home')

    nivell = get_object_or_404(NivellEducatiu, pk=pk)
    if request.method == 'POST':
        if nivell.es_basic:
            messages.error(request, "Els 4 nivells educatius bàsics no es poden eliminar, només modificar.")
        else:
            nom = nivell.nom
            nivell.delete()
            messages.success(request, f"Nivell educatiu «{nom}» eliminat.")
    return redirect('nivells_educatius')


@login_required
def toggle_professor_admin_view(request, pk):
    if not request.user.is_staff:
        messages.error(request, "Només els administradors poden canviar permisos.")
        return redirect('home')

    prof = get_object_or_404(Professor, pk=pk)
    if request.method == 'POST':
        if prof.user == request.user or (prof.user and prof.user.is_superuser):
            messages.error(request, "No es pot treure el permís d'administrador a un superusuari o a tu mateix.")
        else:
            abans = snapshot_object(prof)
            prof.es_admin = not prof.es_admin
            prof.save()
            prof.refresh_from_db()
            registrar_canvi(prof, 'EDITAT', request.user, abans, snapshot_object(prof))
            estat = "administrador" if prof.es_admin else "professor estàndard"
            messages.success(request, f"{prof} ara té rol de {estat}.")
    return redirect('liquidacio')


def _parse_period_filter(request):
    today = date.today()
    periode = request.GET.get('periode', 'mes')
    any_sel = request.GET.get('any') or str(today.year)
    mes = request.GET.get('mes') or today.strftime('%Y-%m')
    setmana = request.GET.get('setmana') or _week_key(today)
    start_date = end_date = None
    periode_label = "Tot l'historial"

    try:
        if periode == 'any':
            y = int(any_sel)
            start_date = date(y, 1, 1)
            end_date = date(y, 12, 31)
            periode_label = f"Any {y}"
        elif periode == 'mes' and '-' in mes:
            y, m = map(int, mes.split('-'))
            start_date = date(y, m, 1)
            end_date = date(y, m, calendar.monthrange(y, m)[1])
            periode_label = _month_label(mes)
        elif periode == 'setmana' and '-W' in setmana:
            y, w = map(int, setmana.split('-W'))
            start_date = date.fromisocalendar(y, w, 1)
            end_date = date.fromisocalendar(y, w, 7)
            periode_label = _week_label(setmana)
        else:
            periode = 'tot'
    except ValueError:
        periode = 'tot'

    return periode, any_sel, mes, setmana, start_date, end_date, periode_label


def _group_by_period(classes_all, pag_alumnes_all, pag_profs_all, despeses_all, key_fn, label_fn):
    buckets = defaultdict(lambda: {
        'ingressos': Decimal('0.00'),
        'meritat': Decimal('0.00'),
        'pagat': Decimal('0.00'),
        'despeses_negoci': Decimal('0.00'),
        'by_prof': defaultdict(lambda: {'meritat': Decimal('0.00'), 'pagat': Decimal('0.00')}),
    })
    for p in pag_alumnes_all:
        buckets[key_fn(p.data)]['ingressos'] += p.import_pagat
    for c in classes_all:
        b = buckets[key_fn(c.data)]
        cost = Decimal(str(c.cost_professor))
        b['meritat'] += cost
        b['by_prof'][str(c.professor_id)]['meritat'] += cost
    for pp in pag_profs_all:
        b = buckets[key_fn(pp.data)]
        b['pagat'] += pp.import_pagat
        b['by_prof'][str(pp.professor_id)]['pagat'] += pp.import_pagat
    for d in despeses_all:
        buckets[key_fn(d.data)]['despeses_negoci'] += d.import_pagat

    rows = []
    for key in sorted(buckets.keys(), reverse=True):
        b = buckets[key]
        despesa_total_pagada = b['pagat'] + b['despeses_negoci']
        by_prof_json = json.dumps({
            pid: {'meritat': float(vals['meritat']), 'pagat': float(vals['pagat'])}
            for pid, vals in b['by_prof'].items()
        })
        rows.append({
            'key': key,
            'label': label_fn(key),
            'ingressos': b['ingressos'],
            'meritat': b['meritat'],
            'pagat': b['pagat'],
            'despeses_negoci': b['despeses_negoci'],
            'despesa_total': despesa_total_pagada,
            'marge': b['ingressos'] - b['meritat'] - b['despeses_negoci'],
            'flux': b['ingressos'] - despesa_total_pagada,
            'prof_breakdown_json': by_prof_json,
        })
    return rows


def _build_liquidacio_context(request):
    periode, any_sel, mes, setmana, start_date, end_date, periode_label = _parse_period_filter(request)

    classes_all = list(Classe.objects.select_related('professor').prefetch_related('alumnes'))
    pag_alumnes_all = list(PagamentAlumne.objects.select_related('recaudador'))
    pag_profs_all = list(PagamentProfessor.objects.select_related('professor'))
    despeses_all = list(DespesaNegoci.objects.select_related('pagat_per', 'pagat_per__professor_profile').all())

    totes_dates = (
        [date.today()]
        + [c.data for c in classes_all]
        + [p.data for p in pag_alumnes_all]
        + [pp.data for pp in pag_profs_all]
        + [d.data for d in despeses_all]
    )
    anys_disponibles = sorted({str(d.year) for d in totes_dates}, reverse=True)
    mesos_disponibles = [{'key': k, 'label': _month_label(k)} for k in sorted({_month_key(d) for d in totes_dates}, reverse=True)]
    setmanes_disponibles = [{'key': k, 'label': _week_label(k)} for k in sorted({_week_key(d) for d in totes_dates}, reverse=True)]

    if start_date and end_date:
        classes_filt = [c for c in classes_all if start_date <= c.data <= end_date]
        pag_alumnes_filt = [p for p in pag_alumnes_all if start_date <= p.data <= end_date]
        pag_profs_filt = [pp for pp in pag_profs_all if start_date <= pp.data <= end_date]
        despeses_filt = [d for d in despeses_all if start_date <= d.data <= end_date]
        recaudacions = (
            PagamentAlumne.objects.filter(data__range=(start_date, end_date))
            .values('recaudador__username')
            .annotate(total_recollit=Sum('import_pagat'))
        )
    else:
        classes_filt, pag_alumnes_filt, pag_profs_filt, despeses_filt = (
            classes_all, pag_alumnes_all, pag_profs_all, despeses_all
        )
        recaudacions = PagamentAlumne.objects.values('recaudador__username').annotate(total_recollit=Sum('import_pagat'))

    total_recaptat = sum((p.import_pagat for p in pag_alumnes_filt), Decimal('0.00'))
    total_despeses_negoci = sum((d.import_pagat for d in despeses_filt), Decimal('0.00'))

    classes_by_prof = defaultdict(list)
    for c in classes_filt:
        classes_by_prof[c.professor_id].append(c)
    pagat_by_prof = defaultdict(lambda: Decimal('0.00'))
    for pp in pag_profs_filt:
        pagat_by_prof[pp.professor_id] += pp.import_pagat

    resum_professors = []
    total_cost_professors = Decimal('0.00')
    total_pagat_professors = Decimal('0.00')

    for prof in Professor.objects.select_related('user').order_by('nom', 'cognoms'):
        c_list = classes_by_prof[prof.id]
        pagat_prof = pagat_by_prof[prof.id]
        if not c_list and pagat_prof == 0:
            continue
        hores_fetes = sum((Decimal(c.durada_minuts) / Decimal('60') for c in c_list), Decimal('0.00')).quantize(Decimal('0.01'))
        meritat = sum((Decimal(str(c.cost_professor)) for c in c_list), Decimal('0.00'))
        pendent = meritat - pagat_prof

        total_cost_professors += meritat
        total_pagat_professors += pagat_prof

        resum_professors.append({
            'professor': prof,
            'num_classes': len(c_list),
            'hores_fetes': hores_fetes,
            'trams_resum': f"{prof.preu_1_alumne}/{prof.preu_2_alumnes}/{prof.preu_3_alumnes}/{prof.preu_4_alumnes}/{prof.preu_5_mes_alumnes} €/h",
            'import_profe': meritat,
            'pagat_prof': pagat_prof,
            'pendent_pagar': pendent,
        })

    desglossament_mensual = _group_by_period(
        classes_filt, pag_alumnes_filt, pag_profs_filt, despeses_filt,
        key_fn=_month_key,
        label_fn=_month_label,
    )
    desglossament_setmanal = _group_by_period(
        classes_filt, pag_alumnes_filt, pag_profs_filt, despeses_filt,
        key_fn=_week_key,
        label_fn=_week_label,
    )

    total_despeses_empresa = total_pagat_professors + total_despeses_negoci

    return {
        'periode': periode,
        'any_sel': any_sel,
        'mes': mes,
        'setmana': setmana,
        'anys_disponibles': anys_disponibles,
        'mesos_disponibles': mesos_disponibles,
        'setmanes_disponibles': setmanes_disponibles,
        'periode_label': periode_label,
        'recaudacions': recaudacions,
        'resum_professors': resum_professors,
        'pagaments_professors': sorted(pag_profs_filt, key=lambda x: (x.data, x.id), reverse=True),
        'despeses_negoci': sorted(despeses_filt, key=lambda x: (x.data, x.id), reverse=True),
        'total_recaptat': total_recaptat,
        'total_cost_professors': total_cost_professors,
        'total_pagat_professors': total_pagat_professors,
        'total_pendent_professors': total_cost_professors - total_pagat_professors,
        'total_despeses_negoci': total_despeses_negoci,
        'total_despeses_empresa': total_despeses_empresa,
        'marge_net': total_recaptat - total_cost_professors - total_despeses_negoci,
        'flux_caixa': total_recaptat - total_despeses_empresa,
        'desglossament_mensual': desglossament_mensual,
        'desglossament_setmanal': desglossament_setmanal,
    }


@login_required
def liquidacio_view(request):
    if not request.user.is_staff:
        messages.error(request, "No tens permís per veure les liquidacions.")
        return redirect('home')
    return render(request, 'gestio/liquidacio.html', _build_liquidacio_context(request))


@login_required
def liquidacio_pdf_view(request):
    if not request.user.is_staff:
        messages.error(request, "No tens permís per descarregar liquidacions.")
        return redirect('home')
    ctx = _build_liquidacio_context(request)
    pdf_bytes = generar_liquidacio_pdf(ctx)
    slug = (
        ctx['any_sel'] if ctx['periode'] == 'any'
        else ctx['mes'] if ctx['periode'] == 'mes'
        else ctx['setmana'] if ctx['periode'] == 'setmana'
        else 'total'
    )
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="liquidacio_{slug}.pdf"'
    return response

@login_required
def admin_classes_view(request):
    if not request.user.is_staff:
        messages.error(request, "Només els administradors poden consultar totes les classes.")
        return redirect('home')

    professor_id = request.GET.get('professor', '').strip()
    alumne_id = request.GET.get('alumne', '').strip()

    classes = Classe.objects.select_related('professor').prefetch_related('alumnes').order_by('-data', '-hora_inici')
    if professor_id.isdigit():
        classes = classes.filter(professor_id=int(professor_id))
    if alumne_id.isdigit():
        classes = classes.filter(alumnes__id=int(alumne_id)).distinct()

    classes_list = list(classes)
    total_hores = sum((Decimal(c.durada_minuts) / Decimal('60') for c in classes_list), Decimal('0.00')).quantize(Decimal('0.01'))
    total_cost = sum((Decimal(str(c.cost_professor)) for c in classes_list), Decimal('0.00'))

    return render(request, 'gestio/admin_classes.html', {
        'classes': classes_list,
        'professors': Professor.objects.order_by('nom', 'cognoms'),
        'alumnes': Alumne.objects.order_by('nom', 'cognoms'),
        'professor_id': professor_id,
        'alumne_id': alumne_id,
        'total_classes': len(classes_list),
        'total_hores': total_hores,
        'total_cost': total_cost,
    })


@login_required
def admin_profes_view(request):
    if not request.user.is_staff:
        messages.error(request, "Només els administradors poden gestionar els professors.")
        return redirect('home')

    q = request.GET.get('q', '').strip()
    professors = list(
        Professor.objects.select_related('user')
        .prefetch_related('materies', 'classes')
        .order_by('nom', 'cognoms')
    )
    if q:
        q_low = q.lower()
        professors = [
            p for p in professors
            if q_low in p.nom.lower() or q_low in p.cognoms.lower()
            or q_low in (p.email or '').lower()
            or (p.user and q_low in p.user.username.lower())
        ]
    for p in professors:
        p.primera_classe = min((c.data for c in p.classes.all()), default=date(2023, 1, 1))
    return render(request, 'gestio/admin_profes.html', {'professors': professors, 'q': q})


@login_required
def editar_profe_view(request, pk):
    if not request.user.is_staff:
        messages.error(request, "Només els administradors poden editar professors.")
        return redirect('home')

    prof = get_object_or_404(Professor, pk=pk)
    form = ProfessorEditForm(request.POST or None, instance=prof)
    if prof.user == request.user or (prof.user and prof.user.is_superuser):
        form.fields.pop('es_admin', None)

    if request.method == 'POST' and form.is_valid():
        updated = _save_with_audit(form, request.user, prof)
        if updated.user_id and updated.user.email != (updated.email or ''):
            updated.user.email = updated.email or ''
            updated.user.save(update_fields=['email'])
        messages.success(request, f"Dades de Prof. {updated.nom} {updated.cognoms} actualitzades.")
        return redirect('admin_profes')

    return render(request, 'gestio/editar_registre.html', {
        'form': form,
        'titol': f"Editar Professor: {prof.nom} {prof.cognoms}",
        'cancel_url': 'admin_profes',
    })


def logout_view(request):
    logout(request)
    return redirect('home')
