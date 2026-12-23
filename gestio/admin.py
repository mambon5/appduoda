from django.contrib import admin
from .models import (
    NivellEducatiu, TarifaProfessor, Materia, Alumne, Professor, Classe, PagamentAlumne, PagamentProfessor,
    DespesaNegoci, RegistreCanvi, snapshot_object, registrar_canvi
)

class AuditAdminMixin:
    """Registra automàticament les edicions i eliminacions fetes des de Django Admin."""
    def save_model(self, request, obj, form, change):
        if change and obj.pk:
            db_obj = obj.__class__.objects.get(pk=obj.pk)
            obj._audit_abans = snapshot_object(db_obj)
        super().save_model(request, obj, form, change)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        if change and hasattr(form.instance, '_audit_abans'):
            form.instance.refresh_from_db()
            despres = snapshot_object(form.instance)
            registrar_canvi(form.instance, 'EDITAT', request.user, form.instance._audit_abans, despres)

    def delete_model(self, request, obj):
        abans = snapshot_object(obj)
        registrar_canvi(obj, 'ELIMINAT', request.user, abans)
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for obj in queryset:
            abans = snapshot_object(obj)
            registrar_canvi(obj, 'ELIMINAT', request.user, abans)
        super().delete_queryset(request, queryset)

@admin.register(NivellEducatiu)
class NivellEducatiuAdmin(admin.ModelAdmin):
    list_display = ('nom', 'ordre', 'preu_alumne_hora', 'preu_1_alumne', 'preu_2_alumnes', 'preu_3_alumnes', 'preu_4_alumnes', 'preu_5_mes_alumnes')
    list_editable = ('ordre', 'preu_alumne_hora', 'preu_1_alumne', 'preu_2_alumnes', 'preu_3_alumnes', 'preu_4_alumnes', 'preu_5_mes_alumnes')
    search_fields = ('nom',)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.es_basic:
            return False
        return super().has_delete_permission(request, obj)


class TarifaProfessorInline(admin.TabularInline):
    model = TarifaProfessor
    extra = 0


@admin.register(Materia)
class MateriaAdmin(admin.ModelAdmin):
    list_display = ('nom',)
    search_fields = ('nom',)

@admin.register(Alumne)
class AlumneAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ('nom', 'cognoms', 'curs', 'telefon', 'nom_pare', 'telefon_pare', 'preu_per_hora', 'saldo_hores', 'actiu')
    list_filter = ('actiu', 'curs')
    search_fields = ('nom', 'cognoms', 'nom_pare', 'telefon', 'telefon_pare')
    filter_horizontal = ('materies',)

    def saldo_hores(self, obj):
        return f"{obj.saldo_hores} h"
    saldo_hores.short_description = "Saldo (h)"

@admin.register(Professor)
class ProfessorAdmin(admin.ModelAdmin):
    list_display = ('nom', 'cognoms', 'user', 'es_admin', 'email', 'telefon', 'preu_1_alumne', 'preu_2_alumnes', 'preu_3_alumnes', 'preu_4_alumnes', 'preu_5_mes_alumnes')
    list_filter = ('es_admin',)
    list_editable = ('es_admin',)
    search_fields = ('nom', 'cognoms', 'email', 'user__username')
    filter_horizontal = ('materies',)
    inlines = [TarifaProfessorInline]
    actions = ['fer_administradors', 'treure_administradors']

    @admin.action(description="Fer administradors els professors seleccionats")
    def fer_administradors(self, request, queryset):
        for prof in queryset:
            prof.es_admin = True
            prof.save()

    @admin.action(description="Treure permisos d'administrador als professors seleccionats")
    def treure_administradors(self, request, queryset):
        for prof in queryset:
            if not (prof.user and prof.user.is_superuser):
                prof.es_admin = False
                prof.save()

@admin.register(Classe)
class ClasseAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ('data', 'hora_inici', 'durada_minuts', 'professor', 'display_alumnes', 'num_alumnes', 'cost_professor')
    list_filter = ('data', 'professor')
    search_fields = ('professor__nom', 'professor__cognoms', 'alumnes__nom', 'alumnes__cognoms', 'comentaris')
    filter_horizontal = ('alumnes',)
    date_hierarchy = 'data'

    def display_alumnes(self, obj):
        return ", ".join([f"{a.nom} {a.cognoms}" for a in obj.alumnes.all()])
    display_alumnes.short_description = "Alumnes"

    def num_alumnes(self, obj):
        return obj.alumnes.count()
    num_alumnes.short_description = "Nº Alumnes"

    def cost_professor(self, obj):
        return f"{obj.cost_professor} €"
    cost_professor.short_description = "Cost Professor"

@admin.register(PagamentAlumne)
class PagamentAlumneAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ('display_alumnes', 'data', 'tipus_pack', 'hores_pagades', 'import_pagat', 'metode_pagament', 'recaudador')
    list_filter = ('data', 'tipus_pack', 'metode_pagament')
    search_fields = ('alumnes__nom', 'alumnes__cognoms', 'concepte')
    filter_horizontal = ('alumnes',)
    date_hierarchy = 'data'

    def display_alumnes(self, obj):
        return ", ".join([f"{a.nom} {a.cognoms}" for a in obj.alumnes.all()])
    display_alumnes.short_description = "Alumnes"

@admin.register(PagamentProfessor)
class PagamentProfessorAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ('professor', 'data', 'import_pagat', 'metode_pagament', 'concepte')
    list_filter = ('data', 'metode_pagament', 'professor')
    search_fields = ('professor__nom', 'concepte')
    date_hierarchy = 'data'

@admin.register(DespesaNegoci)
class DespesaNegociAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ('data', 'concepte', 'pagat_per', 'categoria', 'periodicitat', 'te_factura', 'numero_factura', 'import_pagat', 'metode_pagament')
    list_filter = ('categoria', 'periodicitat', 'te_factura', 'metode_pagament', 'pagat_per', 'data')
    search_fields = ('concepte', 'proveidor', 'numero_factura', 'observacions', 'pagat_per__username')
    date_hierarchy = 'data'

@admin.register(RegistreCanvi)
class RegistreCanviAdmin(admin.ModelAdmin):
    list_display = ('data', 'accio', 'model_nom', 'objecte_id', 'descripcio', 'usuari')
    list_filter = ('accio', 'model_nom', 'usuari', 'data')
    search_fields = ('descripcio', 'usuari__username', 'valors_anteriors', 'valors_nous')
    readonly_fields = ('data', 'accio', 'model_nom', 'objecte_id', 'descripcio', 'usuari', 'valors_anteriors', 'valors_nous')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
