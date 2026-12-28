from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _crear_nivells_inicials(sender, **kwargs):
    from decimal import Decimal
    NivellEducatiu = sender.get_model('NivellEducatiu')
    for nom, ordre, subnivells in [
        ('Primària', 1, 6),
        ('ESO', 2, 4),
        ('Batxillerat', 3, 2),
        ('Universitat', 4, 1),
    ]:
        NivellEducatiu.objects.get_or_create(
            nom=nom,
            defaults={
                'ordre': ordre,
                'num_subnivells': subnivells,
                'preu_1_alumne': Decimal('12.00'),
                'preu_2_alumnes': Decimal('16.00'),
                'preu_3_alumnes': Decimal('20.00'),
                'preu_4_alumnes': Decimal('22.00'),
                'preu_5_mes_alumnes': Decimal('22.00'),
            },
        )


class GestioConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'gestio'

    def ready(self):
        post_migrate.connect(_crear_nivells_inicials, sender=self)
