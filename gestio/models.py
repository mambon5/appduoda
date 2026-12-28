from django.db import models
from django.contrib.auth.models import User
from decimal import Decimal

class NivellEducatiu(models.Model):
    nom = models.CharField(max_length=100, unique=True)
    ordre = models.PositiveIntegerField(default=1, help_text="Ordre jeràrquic per classes amb alumnes de diferents nivells")
    num_subnivells = models.PositiveIntegerField(default=1, verbose_name="Nº de cursos/subnivells")
    preu_1_alumne = models.DecimalField(max_digits=5, decimal_places=2, default=12.00, verbose_name="1 alumne (€/h)")
    preu_2_alumnes = models.DecimalField(max_digits=5, decimal_places=2, default=16.00, verbose_name="2 alumnes (€/h)")
    preu_3_alumnes = models.DecimalField(max_digits=5, decimal_places=2, default=20.00, verbose_name="3 alumnes (€/h)")
    preu_4_alumnes = models.DecimalField(max_digits=5, decimal_places=2, default=22.00, verbose_name="4 alumnes (€/h)")
    preu_5_mes_alumnes = models.DecimalField(max_digits=5, decimal_places=2, default=22.00, verbose_name="5+ alumnes (€/h)")
    preu_alumne_hora = models.DecimalField(max_digits=5, decimal_places=2, default=15.00, verbose_name="Preu alumne (€/h)")

    class Meta:
        verbose_name = "Nivell Educatiu"
        verbose_name_plural = "Nivells Educatius"
        ordering = ['ordre', 'nom']

    def get_preu_hora(self, num_alumnes):
        if num_alumnes <= 0:
            return Decimal('0.00')
        trams = {
            1: self.preu_1_alumne,
            2: self.preu_2_alumnes,
            3: self.preu_3_alumnes,
            4: self.preu_4_alumnes,
        }
        return trams.get(num_alumnes, self.preu_5_mes_alumnes)

    NIVELLS_BASICS = ('Primària', 'ESO', 'Batxillerat', 'Universitat')

    @property
    def es_basic(self):
        return self.nom in self.NIVELLS_BASICS

    def get_subnivell_label(self, idx):
        if self.num_subnivells <= 1:
            return self.nom
        ordinals = {1: '1r', 2: '2n', 3: '3r', 4: '4t', 5: '5è', 6: '6è'}
        ord_txt = ordinals.get(idx, f"{idx}è")
        return f"{ord_txt} {self.nom}"

    def get_subnivells_choices(self):
        total = max(1, self.num_subnivells)
        return [(f"N{self.id}_{i}", self.get_subnivell_label(i)) for i in range(1, total + 1)]

    def __str__(self):
        return self.nom


class Materia(models.Model):
    nom = models.CharField(max_length=100, unique=True)

    class Meta:
        verbose_name = "Matèria"
        verbose_name_plural = "Matèries"
        ordering = ['nom']

    NIVELLS_BASICS = ('Primària', 'ESO', 'Batxillerat', 'Universitat')

    @property
    def es_basic(self):
        return self.nom in self.NIVELLS_BASICS

    def get_subnivell_label(self, idx):
        if self.num_subnivells <= 1:
            return self.nom
        ordinals = {1: '1r', 2: '2n', 3: '3r', 4: '4t', 5: '5è', 6: '6è'}
        ord_txt = ordinals.get(idx, f"{idx}è")
        return f"{ord_txt} {self.nom}"

    def get_subnivells_choices(self):
        total = max(1, self.num_subnivells)
        return [(f"N{self.id}_{i}", self.get_subnivell_label(i)) for i in range(1, total + 1)]

    def __str__(self):
        return self.nom

class Alumne(models.Model):
    CURSOS = [
        # Primària
        ('1PRI', '1r de Primària'),
        ('2PRI', '2n de Primària'),
        ('3PRI', '3r de Primària'),
        ('4PRI', '4t de Primària'),
        ('5PRI', '5è de Primària'),
        ('6PRI', '6è de Primària'),
        # ESO
        ('1ESO', "1r d'ESO"),
        ('2ESO', "2n d'ESO"),
        ('3ESO', "3r d'ESO"),
        ('4ESO', "4t d'ESO"),
        # Batxillerat i Universitat
        ('1BATX', '1r de Batxillerat'),
        ('2BATX', '2n de Batxillerat'),
        ('UNI', 'Universitat'),
    ]
    nom = models.CharField(max_length=100)
    cognoms = models.CharField(max_length=100)
    email = models.EmailField(blank=True, null=True)
    telefon = models.CharField(max_length=20, blank=True, null=True)
    nom_pare = models.CharField(max_length=150, blank=True, null=True, verbose_name="Nom pare/mare")
    telefon_pare = models.CharField(max_length=20, blank=True, null=True)
    email_pare = models.EmailField(blank=True, null=True, verbose_name="Email pare/mare")
    adreca = models.CharField(max_length=255, blank=True, null=True)
    nom_centre = models.CharField(max_length=100, blank=True, null=True, verbose_name="Escola/Centre")
    curs = models.CharField(max_length=20, default='ESO')
    nivell_educatiu_fk = models.ForeignKey(
        NivellEducatiu,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alumnes',
        verbose_name="Nivell educatiu",
    )
    materies = models.ManyToManyField(Materia, blank=True)
    preu_per_hora = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    actiu = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Alumne"
        verbose_name_plural = "Alumnes"

    def get_curs_display(self):
        val = self.curs or ''
        if val.startswith('N') and '_' in val:
            try:
                nid, idx = val[1:].split('_', 1)
                niv = NivellEducatiu.objects.filter(pk=int(nid)).first()
                if niv:
                    return niv.get_subnivell_label(int(idx))
            except (ValueError, TypeError):
                pass
        return dict(self.CURSOS).get(val, val)

    def __str__(self):
        return f"{self.nom} {self.cognoms} ({self.get_curs_display()})"

    @property
    def total_hores_pagades(self):
        return sum([p.hores_pagades for p in self.pagaments.all()]) or Decimal('0.00')

    @property
    def total_hores_fetes(self):
        return sum([Decimal(str(c.durada_minuts / 60)) for c in self.classes.all()]) or Decimal('0.00')

    @property
    def saldo_hores(self):
        return round(float(self.total_hores_pagades - self.total_hores_fetes), 2)

    @property
    def saldo(self):
        return self.saldo_hores

    @property
    def nivell_educatiu(self):
        if self.nivell_educatiu_fk_id:
            return self.nivell_educatiu_fk
        curs = (self.curs or '').upper()
        if 'PRI' in curs:
            nom = 'Primària'
        elif 'BATX' in curs:
            nom = 'Batxillerat'
        elif 'UNI' in curs:
            nom = 'Universitat'
        else:
            nom = 'ESO'
        return NivellEducatiu.objects.filter(nom=nom).first()

class Professor(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='professor_profile', null=True, blank=True)
    nom = models.CharField(max_length=100)
    cognoms = models.CharField(max_length=100)
    email = models.EmailField(blank=True, null=True)
    telefon = models.CharField(max_length=20, blank=True, null=True)
    adreca = models.CharField(max_length=255, blank=True, null=True)
    materies = models.ManyToManyField(Materia, blank=True)
    
    # Trams de preus per hora segons nº d'alumnes (genèrics / per defecte)
    preu_1_alumne = models.DecimalField(max_digits=5, decimal_places=2, default=12.00)
    preu_2_alumnes = models.DecimalField(max_digits=5, decimal_places=2, default=16.00)
    preu_3_alumnes = models.DecimalField(max_digits=5, decimal_places=2, default=20.00)
    preu_4_alumnes = models.DecimalField(max_digits=5, decimal_places=2, default=22.00)
    preu_5_mes_alumnes = models.DecimalField(max_digits=5, decimal_places=2, default=22.00)

    es_admin = models.BooleanField(default=False, verbose_name="És administrador")

    class Meta:
        verbose_name = "Professor"
        verbose_name_plural = "Professors"

    def save(self, *args, **kwargs):
        if self.user_id and self.user.is_superuser:
            self.es_admin = True
        super().save(*args, **kwargs)
        if self.user_id and not self.user.is_superuser and self.user.is_staff != self.es_admin:
            self.user.is_staff = self.es_admin
            self.user.save(update_fields=['is_staff'])

    def get_preu_hora(self, num_alumnes, nivell=None):
        if num_alumnes <= 0:
            return Decimal('0.00')
        if isinstance(nivell, NivellEducatiu):
            tarifa = self.tarifes.filter(nivell=nivell).first()
            if tarifa:
                return tarifa.get_preu_hora(num_alumnes)
            return nivell.get_preu_hora(num_alumnes)
        trams = {
            1: self.preu_1_alumne,
            2: self.preu_2_alumnes,
            3: self.preu_3_alumnes,
            4: self.preu_4_alumnes,
        }
        return trams.get(num_alumnes, self.preu_5_mes_alumnes)

    def __str__(self):
        return f"{self.nom} {self.cognoms}"


class TarifaProfessor(models.Model):
    professor = models.ForeignKey(Professor, on_delete=models.CASCADE, related_name='tarifes')
    nivell = models.ForeignKey(NivellEducatiu, on_delete=models.CASCADE, related_name='tarifes_professors')
    preu_1_alumne = models.DecimalField(max_digits=5, decimal_places=2, default=12.00, verbose_name="1 alumne (€/h)")
    preu_2_alumnes = models.DecimalField(max_digits=5, decimal_places=2, default=16.00, verbose_name="2 alumnes (€/h)")
    preu_3_alumnes = models.DecimalField(max_digits=5, decimal_places=2, default=20.00, verbose_name="3 alumnes (€/h)")
    preu_4_alumnes = models.DecimalField(max_digits=5, decimal_places=2, default=22.00, verbose_name="4 alumnes (€/h)")
    preu_5_mes_alumnes = models.DecimalField(max_digits=5, decimal_places=2, default=22.00, verbose_name="5+ alumnes (€/h)")
    preu_alumne_hora = models.DecimalField(max_digits=5, decimal_places=2, default=15.00, verbose_name="Preu alumne (€/h)")

    class Meta:
        verbose_name = "Tarifa de Professor"
        verbose_name_plural = "Tarifes de Professors"
        unique_together = ('professor', 'nivell')
        ordering = ['nivell__ordre', 'nivell__nom']

    def get_preu_hora(self, num_alumnes):
        if num_alumnes <= 0:
            return Decimal('0.00')
        trams = {
            1: self.preu_1_alumne,
            2: self.preu_2_alumnes,
            3: self.preu_3_alumnes,
            4: self.preu_4_alumnes,
        }
        return trams.get(num_alumnes, self.preu_5_mes_alumnes)

    def __str__(self):
        return f"{self.professor} - {self.nivell}"

class Classe(models.Model):
    data = models.DateField()
    hora_inici = models.TimeField()
    durada_minuts = models.PositiveIntegerField(default=60)
    professor = models.ForeignKey(Professor, on_delete=models.CASCADE, related_name='classes')
    alumnes = models.ManyToManyField(Alumne, related_name='classes')
    materia = models.ForeignKey(Materia, on_delete=models.SET_NULL, null=True, blank=True, related_name='classes', verbose_name="Assignatura")
    import_manual = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True, verbose_name="Import manual (€)")
    meritat_manual = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True, verbose_name="Diners meritats profe (€)")
    comentaris = models.TextField(blank=True, null=True)

    class Meta:
        verbose_name = "Classe"
        verbose_name_plural = "Classes"

    @property
    def nivell_classe(self):
        nivells = [a.nivell_educatiu for a in self.alumnes.all() if a.nivell_educatiu]
        if not nivells:
            return None
        return max(nivells, key=lambda n: n.ordre)

    @property
    def cost_professor(self):
        """Salari meritat pel professor (manual si s'indica, sinó segons tarifes pròpies per nivell i nº d'alumnes)."""
        if self.meritat_manual is not None:
            return round(float(self.meritat_manual), 2)
        hores = self.durada_minuts / 60
        alumnes = list(self.alumnes.all())
        nivell = self.nivell_classe
        return round(float(self.professor.get_preu_hora(len(alumnes), nivell=nivell)) * hores, 2)

    @property
    def import_alumnes(self):
        """Import que han de pagar els alumnes per aquesta classe (manual si s'indica, sinó segons nivell/alumne)."""
        if self.import_manual is not None:
            return round(float(self.import_manual), 2)
        hores = Decimal(self.durada_minuts) / Decimal('60')
        nivell_default = self.nivell_classe
        default_hora = nivell_default.preu_alumne_hora if nivell_default else Decimal('15.00')
        total = Decimal('0.00')
        for a in self.alumnes.all():
            if a.preu_per_hora is not None:
                preu_h = a.preu_per_hora
            elif a.nivell_educatiu:
                preu_h = a.nivell_educatiu.preu_alumne_hora
            else:
                preu_h = default_hora
            total += preu_h * hores
        return round(float(total), 2)

    def __str__(self):
        return f"{self.data} - {self.professor} ({self.alumnes.count()} alumnes)"

class PagamentAlumne(models.Model):
    PACKS = [
        ('4', 'Mensual 1h/setmana (4h)'),
        ('8', 'Mensual 2h/setmana (8h)'),
        ('12', 'Mensual 3h/setmana (12h)'),
        ('ALTRES', 'Hores soltes / Personalitzat'),
    ]
    alumnes = models.ManyToManyField(Alumne, related_name='pagaments')
    recaudador = models.ForeignKey(User, on_delete=models.SET_NULL, related_name='pagaments_recollits', null=True, blank=True)
    data = models.DateField()
    tipus_pack = models.CharField(max_length=10, choices=PACKS, default='4')
    hores_pagades = models.DecimalField(max_digits=5, decimal_places=2, default=4.00, help_text="Total d'hores que cobreix aquest pagament")
    import_pagat = models.DecimalField(max_digits=10, decimal_places=2)
    metode_pagament = models.CharField(max_length=50, choices=[('Efectiu', 'Efectiu'), ('Transferencia', 'Transferència'), ('Bizum', 'Bizum')], default='Efectiu')
    concepte = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        verbose_name = "Pagament Alumne"
        verbose_name_plural = "Pagaments Alumnes"

    def __str__(self):
        noms = ", ".join([a.nom for a in self.alumnes.all()])
        return f"{noms} - {self.import_pagat}€ ({self.hores_pagades}h)"

class PagamentProfessor(models.Model):
    professor = models.ForeignKey(Professor, on_delete=models.CASCADE, related_name='pagaments_rebuts')
    data = models.DateField()
    import_pagat = models.DecimalField(max_digits=10, decimal_places=2)
    concepte = models.CharField(max_length=255, blank=True, null=True)
    metode_pagament = models.CharField(max_length=50, choices=[('Efectiu', 'Efectiu'), ('Transferencia', 'Transferència'), ('Bizum', 'Bizum')], default='Efectiu')

    class Meta:
        verbose_name = "Pagament Professor"
        verbose_name_plural = "Pagaments Professors"

    def __str__(self):
        return f"Pagament a Prof. {self.professor} - {self.import_pagat}€ ({self.data})"


class DespesaNegoci(models.Model):
    CATEGORIES = [
        ('LLOGUER', 'Lloguer'),
        ('SUBMINISTRAMENTS', 'Aigua / Llum / Internet'),
        ('MATERIAL', 'Material / Manteniment'),
        ('IMPOSTOS', 'Impostos / Gestoria'),
        ('ALTRES', 'Altres despeses'),
    ]
    PERIODICITATS = [
        ('PUNTUAL', 'Puntual'),
        ('RECURRENT', 'Recurrent (periòdica)'),
    ]
    METODES = [
        ('Transferencia', 'Transferència'),
        ('Domiciliacio', 'Domiciliació bancària'),
        ('Efectiu', 'Efectiu'),
        ('Bizum', 'Bizum'),
    ]
    concepte = models.CharField(max_length=255)
    categoria = models.CharField(max_length=20, choices=CATEGORIES, default='LLOGUER')
    periodicitat = models.CharField(max_length=15, choices=PERIODICITATS, default='PUNTUAL')
    te_factura = models.BooleanField(default=True, verbose_name="Té factura")
    numero_factura = models.CharField(max_length=100, blank=True, null=True, verbose_name="Núm. factura")
    proveidor = models.CharField(max_length=150, blank=True, null=True, verbose_name="Proveïdor")
    data = models.DateField()
    import_pagat = models.DecimalField(max_digits=10, decimal_places=2)
    metode_pagament = models.CharField(max_length=50, choices=METODES, default='Transferencia')
    observacions = models.TextField(blank=True, null=True)
    pagat_per = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name='despeses_pagades',
        null=True,
        blank=False,
        verbose_name="Qui ha pagat",
    )
    registrat_per = models.ForeignKey(User, on_delete=models.SET_NULL, related_name='despeses_registrades', null=True, blank=True)

    class Meta:
        verbose_name = "Despesa del Negoci"
        verbose_name_plural = "Despeses del Negoci"
        ordering = ['-data', '-id']

    @property
    def nom_pagador(self):
        if not self.pagat_per:
            return "-"
        prof = getattr(self.pagat_per, 'professor_profile', None)
        if prof:
            return f"{prof.nom} {prof.cognoms}"
        return self.pagat_per.get_full_name() or self.pagat_per.username

    def __str__(self):
        factura_txt = "amb factura" if self.te_factura else "sense factura"
        return f"{self.concepte} ({self.get_periodicitat_display()}, {factura_txt}) - {self.import_pagat}€"


class RegistreCanvi(models.Model):
    ACCIONS = [
        ('EDITAT', 'Editat'),
        ('ELIMINAT', 'Eliminat'),
    ]
    model_nom = models.CharField(max_length=50)
    objecte_id = models.PositiveIntegerField()
    descripcio = models.CharField(max_length=255)
    accio = models.CharField(max_length=10, choices=ACCIONS)
    usuari = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    data = models.DateTimeField(auto_now_add=True)
    valors_anteriors = models.JSONField(default=dict)
    valors_nous = models.JSONField(default=dict, blank=True, null=True)

    class Meta:
        verbose_name = "Registre de Canvi"
        verbose_name_plural = "Registre de Canvis"
        ordering = ['-data']

    def __str__(self):
        qui = self.usuari.username if self.usuari else "Sistema"
        return f"[{self.get_accio_display()}] {self.model_nom} #{self.objecte_id} per {qui}"


def snapshot_object(obj):
    """Captura els valors actuals d'un objecte (camps escalars i M2M) en format JSON."""
    data = {}
    for f in obj._meta.fields:
        if f.name == 'id':
            continue
        val = getattr(obj, f.name)
        if isinstance(val, models.Model):
            data[f.name] = str(val)
        elif hasattr(val, 'isoformat'):
            data[f.name] = val.isoformat()
        elif isinstance(val, Decimal):
            data[f.name] = str(val)
        else:
            data[f.name] = val
    for f in obj._meta.many_to_many:
        data[f.name] = [str(x) for x in getattr(obj, f.name).all()]
    return data


def registrar_canvi(obj, accio, usuari, abans, despres=None):
    """Guarda un registre de canvi només amb els camps modificats (o tots els inicials si s'elimina)."""
    if accio == 'EDITAT' and despres is not None:
        canvis_abans = {k: abans[k] for k in abans if abans[k] != despres.get(k)}
        canvis_nous = {k: despres[k] for k in despres if abans.get(k) != despres[k]}
        if not canvis_abans:
            return None
        valors_anteriors, valors_nous = canvis_abans, canvis_nous
    else:
        valors_anteriors, valors_nous = abans, {}

    return RegistreCanvi.objects.create(
        model_nom=obj.__class__.__name__,
        objecte_id=obj.pk,
        descripcio=str(obj)[:255],
        accio=accio,
        usuari=usuari if (usuari and usuari.is_authenticated) else None,
        valors_anteriors=valors_anteriors,
        valors_nous=valors_nous,
    )
