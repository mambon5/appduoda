import datetime
from django import forms
from django.contrib.auth.models import User
from .models import Professor, Classe, Alumne, PagamentAlumne, PagamentProfessor, DespesaNegoci, Materia, NivellEducatiu

class EmailVerificationForm(forms.Form):
    code = forms.CharField(max_length=6, label="Codi de verificació", widget=forms.TextInput(attrs={'class': 'form-control'}))

class ProfessorRegistrationForm(forms.ModelForm):
    username = forms.CharField(max_length=150, label="Nom d'usuari")
    password = forms.CharField(widget=forms.PasswordInput, label="Contrasenya")
    confirm_password = forms.CharField(widget=forms.PasswordInput, label="Confirma Contrasenya")
    email = forms.EmailField(required=True, label="Email")
    materies = forms.ModelMultipleChoiceField(
        queryset=Materia.objects.all(),
        required=False,
        label="Matèries que pots impartir",
        widget=forms.SelectMultiple(attrs={'class': 'select2'})
    )

    class Meta:
        model = Professor
        fields = ['nom', 'cognoms', 'email', 'telefon', 'adreca', 'materies']

    def clean_username(self):
        username = self.cleaned_data.get("username")
        if username and User.objects.filter(username=username).exists():
            raise forms.ValidationError("Aquest nom d'usuari ja està registrat.")
        return username

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")

        if password != confirm_password:
            raise forms.ValidationError("Les contrasenyes no coincideixen.")
        return cleaned_data


class ProfessorEditForm(forms.ModelForm):
    materies = forms.ModelMultipleChoiceField(
        queryset=Materia.objects.all(),
        required=False,
        label="Matèries",
        widget=forms.SelectMultiple(attrs={'class': 'select2'})
    )

    class Meta:
        model = Professor
        fields = [
            'nom', 'cognoms', 'email', 'telefon', 'adreca', 'materies',
            'preu_1_alumne', 'preu_2_alumnes', 'preu_3_alumnes', 'preu_4_alumnes', 'preu_5_mes_alumnes',
            'es_admin',
        ]
        widgets = {
            'es_admin': forms.CheckboxInput(attrs={'style': 'width: auto; margin-right: 0.5rem;'}),
        }

class ClasseForm(forms.ModelForm):
    alumnes = forms.ModelMultipleChoiceField(
        queryset=Alumne.objects.filter(actiu=True),
        label="Alumnes assistents",
        widget=forms.SelectMultiple(attrs={'class': 'select2', 'data-placeholder': 'Selecciona un o més alumnes'})
    )
    DURADA_CHOICES = [
        (30, '30 minuts'),
        (45, '45 minuts'),
        (60, '1 hora (60 min)'),
        (90, '1h 30m (90 min)'),
        (120, '2 hores (120 min)'),
        (150, '2h 30m (150 min)'),
        (180, '3 hores (180 min)'),
        (210, '3 hores 30min (210 min)'),
        (240, '4 hores (240 min)'),
        (270, '4 hores 30min (270 min)'),
        (300, '5 hores (300 min)'),
        (330, '5 hores 30min (330 min)'),
        (360, '6 hores (360 min)'),
    ]
    durada_minuts = forms.ChoiceField(
        choices=DURADA_CHOICES,
        initial=60,
        label="Durada",
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    data = forms.DateField(
        initial=datetime.date.today,
        label="Data",
        widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'form-control'})
    )
    hora_inici = forms.TimeField(
        label="Hora d'inici",
        widget=forms.TimeInput(format='%H:%M', attrs={'type': 'time', 'class': 'form-control'})
    )
    materia = forms.ModelChoiceField(
        queryset=Materia.objects.all(),
        required=False,
        label="Assignatura",
        empty_label="-- Selecciona assignatura --",
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    nova_materia = forms.CharField(
        max_length=100,
        required=False,
        label="O crea una nova assignatura",
        widget=forms.TextInput(attrs={'placeholder': "Escriu-la si no surt a la llista...", 'class': 'form-control'})
    )

    class Meta:
        model = Classe
        fields = ['alumnes', 'materia', 'data', 'hora_inici', 'durada_minuts', 'import_manual', 'meritat_manual', 'comentaris']
        widgets = {
            'import_manual': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'Preu alumne automàtic si es deixa buit', 'class': 'form-control'}),
            'meritat_manual': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'Calculat per defecte (editable)', 'class': 'form-control'}),
            'comentaris': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Observacions o temari de la classe...'}),
        }

    def save(self, commit=True):
        instance = super().save(commit=False)
        nova = (self.cleaned_data.get('nova_materia') or '').strip()
        if nova:
            materia_obj, _ = Materia.objects.get_or_create(nom=nova)
            instance.materia = materia_obj
        if commit:
            instance.save()
            self.save_m2m()
        return instance


class ProfessorEditForm(forms.ModelForm):
    class Meta:
        model = Professor
        fields = ['nom', 'cognoms', 'email', 'telefon', 'adreca']


class NivellEducatiuForm(forms.ModelForm):
    class Meta:
        model = NivellEducatiu
        fields = [
            'nom', 'ordre', 'num_subnivells', 'preu_alumne_hora',
            'preu_1_alumne', 'preu_2_alumnes', 'preu_3_alumnes', 'preu_4_alumnes', 'preu_5_mes_alumnes',
        ]
        widgets = {
            'nom': forms.TextInput(attrs={'placeholder': "Ex: Cicle Superior / Adults", 'class': 'form-control'}),
            'ordre': forms.NumberInput(attrs={'min': '1', 'class': 'form-control'}),
            'num_subnivells': forms.NumberInput(attrs={'min': '1', 'max': '12', 'class': 'form-control'}),
            'preu_alumne_hora': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
            'preu_1_alumne': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
            'preu_2_alumnes': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
            'preu_3_alumnes': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
            'preu_4_alumnes': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
            'preu_5_mes_alumnes': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
        }

class AlumneRegistrationForm(forms.ModelForm):
    curs = forms.ChoiceField(
        label="Curs Escolar",
        choices=[],
        widget=forms.Select(attrs={'class': 'form-control'}),
    )
    materies = forms.ModelMultipleChoiceField(
        queryset=Materia.objects.all(),
        required=False,
        label="Matèries de reforç",
        widget=forms.SelectMultiple(attrs={'class': 'select2', 'data-placeholder': 'Selecciona les matèries'})
    )

    class Meta:
        model = Alumne
        fields = ['nom', 'cognoms', 'curs', 'materies', 'telefon', 'nom_pare', 'telefon_pare', 'email_pare', 'adreca', 'nom_centre']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        choices = []
        for niv in NivellEducatiu.objects.all():
            choices.extend(niv.get_subnivells_choices())
        if not choices:
            choices = list(Alumne.CURSOS)
        else:
            existing_codes = {c[0] for c in choices}
            if self.instance and self.instance.pk and self.instance.curs and self.instance.curs not in existing_codes:
                choices.append((self.instance.curs, self.instance.get_curs_display()))
        self.fields['curs'].choices = choices

    def save(self, commit=True):
        instance = super().save(commit=False)
        curs_val = self.cleaned_data.get('curs', '')
        if curs_val.startswith('N') and '_' in curs_val:
            try:
                nid = int(curs_val[1:].split('_', 1)[0])
                instance.nivell_educatiu_fk = NivellEducatiu.objects.filter(pk=nid).first()
            except (ValueError, TypeError):
                pass
        if commit:
            instance.save()
            self.save_m2m()
        return instance


class AlumneEditForm(AlumneRegistrationForm):
    class Meta(AlumneRegistrationForm.Meta):
        fields = AlumneRegistrationForm.Meta.fields + ['preu_per_hora', 'actiu']
        widgets = {
            'actiu': forms.CheckboxInput(attrs={'style': 'width: auto; margin-right: 0.5rem;'}),
        }

class PagamentAlumneForm(forms.ModelForm):
    alumnes = forms.ModelMultipleChoiceField(
        queryset=Alumne.objects.filter(actiu=True),
        label="Alumne(s)",
        widget=forms.SelectMultiple(attrs={'class': 'select2', 'data-placeholder': 'Tria un o diversos alumnes (ex: germans)'})
    )
    recaudador = forms.ModelChoiceField(
        queryset=User.objects.filter(is_active=True).select_related('professor_profile').order_by('username'),
        required=True,
        label="Professor / Recaudador",
        empty_label="-- Selecciona recaudador --",
        widget=forms.Select(attrs={'class': 'form-control'}),
    )
    data = forms.DateField(
        initial=datetime.date.today,
        label="Data del pagament",
        widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'form-control'})
    )

    class Meta:
        model = PagamentAlumne
        fields = ['alumnes', 'recaudador', 'data', 'tipus_pack', 'hores_pagades', 'import_pagat', 'metode_pagament', 'concepte']
        widgets = {
            'tipus_pack': forms.Select(attrs={'id': 'id_tipus_pack', 'class': 'form-control'}),
            'hores_pagades': forms.NumberInput(attrs={'id': 'id_hores_pagades', 'step': '0.5', 'min': '0.5', 'class': 'form-control'}),
            'import_pagat': forms.NumberInput(attrs={'id': 'id_import_pagat', 'step': '0.01', 'min': '0.01', 'class': 'form-control'}),
            'metode_pagament': forms.Select(attrs={'class': 'form-control'}),
            'concepte': forms.TextInput(attrs={'placeholder': "Ex: Mensualitat abril", 'class': 'form-control'}),
        }

# Retenim PagamentPareForm com a alias per retrocompatibilitat si calgués
PagamentPareForm = PagamentAlumneForm


class PagamentProfessorForm(forms.ModelForm):
    data = forms.DateField(
        initial=datetime.date.today,
        label="Data del pagament",
        widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'form-control'})
    )

    class Meta:
        model = PagamentProfessor
        fields = ['professor', 'data', 'import_pagat', 'metode_pagament', 'concepte']
        widgets = {
            'professor': forms.Select(attrs={'class': 'form-control'}),
            'import_pagat': forms.NumberInput(attrs={'step': '0.01', 'min': '0.01', 'class': 'form-control'}),
            'metode_pagament': forms.Select(attrs={'class': 'form-control'}),
            'concepte': forms.TextInput(attrs={'placeholder': "Ex: Salari novembre / Liquidació setmanal", 'class': 'form-control'}),
        }


class UserChoiceField(forms.ModelChoiceField):
    """Mostra el nom complet del professor (si en té) juntament amb el nom d'usuari."""
    def label_from_instance(self, obj):
        prof = getattr(obj, 'professor_profile', None)
        if prof:
            return f"{prof.nom} {prof.cognoms} ({obj.username})"
        full = obj.get_full_name()
        return f"{full} ({obj.username})" if full else obj.username


class DespesaNegociForm(forms.ModelForm):
    pagat_per = UserChoiceField(
        queryset=User.objects.filter(is_active=True).select_related('professor_profile').order_by('username'),
        required=True,
        label="Qui ha pagat",
        empty_label="-- Selecciona qui ha pagat --",
        widget=forms.Select(attrs={'class': 'form-control'}),
    )
    data = forms.DateField(
        initial=datetime.date.today,
        required=True,
        label="Data",
        widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'form-control'})
    )

    class Meta:
        model = DespesaNegoci
        fields = [
            'concepte', 'pagat_per', 'categoria', 'periodicitat', 'import_pagat',
            'data', 'metode_pagament', 'te_factura', 'numero_factura',
            'proveidor', 'observacions',
        ]
        widgets = {
            'concepte': forms.TextInput(attrs={'placeholder': "Ex: Lloguer local novembre / Factura aigua", 'class': 'form-control'}),
            'categoria': forms.Select(attrs={'class': 'form-control'}),
            'periodicitat': forms.Select(attrs={'class': 'form-control'}),
            'import_pagat': forms.NumberInput(attrs={'step': '0.01', 'min': '0.01', 'class': 'form-control'}),
            'metode_pagament': forms.Select(attrs={'class': 'form-control'}),
            'te_factura': forms.CheckboxInput(attrs={'style': 'width: auto; margin-right: 0.5rem;'}),
            'numero_factura': forms.TextInput(attrs={'placeholder': "Ex: F-2026-014 (si escau)", 'class': 'form-control'}),
            'proveidor': forms.TextInput(attrs={'placeholder': "Ex: Aigües de Barcelona / Propietari", 'class': 'form-control'}),
            'observacions': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Notes addicionals (opcional)...', 'class': 'form-control'}),
        }
