
# simlar import classes i alumnes antics:# 1. Simular sense guardar res
# python manage.py importar_tsv old_classes --dry-run

# # 2. Importar de debò (després de fer còpia de seguretat de la BD)
# python manage.py importar_tsv old_classes

from collections import defaultdict
from datetime import date, datetime, time
import csv
from decimal import Decimal
from pathlib import Path

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

from gestio.models import Alumne, Classe, PagamentAlumne, Professor


def netejar(valor):
    if valor is None:
        return ""
    text = str(valor).strip()
    if text.upper() == "NULL":
        return ""
    return text


def separar_nom_cognoms(nom_complet):
    parts = netejar(nom_complet).split()
    if not parts:
        return "Sense nom", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


def temps_a_minuts(valor_temps):
    text = netejar(valor_temps)
    if not text:
        return 60
    parts = text.split(":")
    try:
        hores = int(parts[0])
        minuts = int(parts[1]) if len(parts) > 1 else 0
        segons = int(parts[2]) if len(parts) > 2 else 0
        total = hores * 60 + minuts + (1 if segons >= 30 else 0)
        return total if total > 0 else 60
    except (ValueError, IndexError):
        return 60


def parse_data(valor_data):
    text = netejar(valor_data)
    if not text:
        return date.today()
    return datetime.strptime(text[:10], "%Y-%m-%d").date()


class Command(BaseCommand):
    help = "Importa alumnes.tsv, profes.tsv i registre_clases.tsv amb les regles acordades."

    def add_arguments(self, parser):
        parser.add_argument("directori", type=str, help="Carpeta on hi ha els .tsv")
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simula la importació sense guardar canvis a la base de dades.",
        )

    def handle(self, *args, **options):
        base_dir = Path(options["directori"])
        dry_run = options["dry_run"]

        fitxer_alumnes = base_dir / "alumnes.tsv"
        fitxer_profes = base_dir / "profes.tsv"
        fitxer_classes = base_dir / "registre_clases.tsv"

        for f in (fitxer_alumnes, fitxer_profes, fitxer_classes):
            if not f.exists():
                self.stderr.write(self.style.ERROR(f"No s'ha trobat el fitxer: {f}"))
                return

        alumnes_per_acronim = {}
        profes_per_acronim = {}
        minuts_fets_per_alumne = defaultdict(int)
        ultima_data_classe_alumne = {}

        stats = {
            "profes_creats": 0,
            "users_creats": 0,
            "alumnes_creats": 0,
            "classes_creades": 0,
            "ajustaments_creats": 0,
            "classes_sense_alumne": 0,
            "classes_sense_profe": 0,
        }

        try:
            with transaction.atomic():
                # 1. Professors + User per defecte
                with fitxer_profes.open(mode="r", encoding="utf-8", newline="") as f:
                    reader = csv.DictReader(f, delimiter="\t")
                    for row in reader:
                        acronim = netejar(row.get("acronim"))
                        nom_complet = netejar(row.get("nom"))
                        if not acronim and not nom_complet:
                            continue

                        nom, cognoms = separar_nom_cognoms(nom_complet or acronim)
                        email = netejar(row.get("email")) or "na@gmail.com"
                        telefon = netejar(row.get("telefon"))[:20] or None
                        adreca = netejar(row.get("adreça"))[:255] or None

                        base_username = (acronim or nom.lower())[:150]
                        username = base_username
                        sufix = 1
                        while User.objects.filter(username=username).exists():
                            username = f"{base_username[:140]}_{sufix}"
                            sufix += 1

                        user = User(
                            username=username,
                            first_name=nom[:150],
                            last_name=cognoms[:150],
                            email=email,
                            is_staff=False,
                            is_active=True,
                        )
                        user.set_unusable_password()
                        user.save()
                        stats["users_creats"] += 1

                        profe = Professor.objects.create(
                            user=user,
                            nom=nom[:100],
                            cognoms=cognoms[:100],
                            email=email,
                            telefon=telefon,
                            adreca=adreca,
                            es_admin=False,
                        )
                        stats["profes_creats"] += 1
                        if acronim:
                            profes_per_acronim[acronim] = profe

                # 2. Alumnes
                with fitxer_alumnes.open(mode="r", encoding="utf-8", newline="") as f:
                    reader = csv.DictReader(f, delimiter="\t")
                    for row in reader:
                        acronim = netejar(row.get("acronim"))
                        nom_complet = netejar(row.get("nom"))
                        if not acronim and not nom_complet:
                            continue

                        nom, cognoms = separar_nom_cognoms(nom_complet or acronim)
                        email = netejar(row.get("email")) or "na@gmail.com"
                        telefon = netejar(row.get("telefon"))[:20] or None
                        adreca = netejar(row.get("adreça"))[:255] or None

                        alumne = Alumne.objects.create(
                            nom=nom[:100],
                            cognoms=cognoms[:100],
                            email=email,
                            telefon=telefon,
                            adreca=adreca,
                            curs="1ESO",
                            actiu=True,
                        )
                        stats["alumnes_creats"] += 1
                        if acronim:
                            alumnes_per_acronim[acronim] = alumne

                # 3. Classes
                hora_defecte = time(17, 0, 0)
                with fitxer_classes.open(mode="r", encoding="utf-8", newline="") as f:
                    reader = csv.DictReader(f, delimiter="\t")
                    for row in reader:
                        acr_profe = netejar(row.get("nom_profe"))
                        acr_alumne = netejar(row.get("nom_alumne"))
                        profe = profes_per_acronim.get(acr_profe)
                        alumne = alumnes_per_acronim.get(acr_alumne)

                        if not profe:
                            stats["classes_sense_profe"] += 1
                            continue
                        if not alumne:
                            stats["classes_sense_alumne"] += 1
                            continue

                        data_classe = parse_data(row.get("dia"))
                        durada = temps_a_minuts(row.get("temps"))
                        comentari = netejar(row.get("comentari")) or None

                        classe = Classe.objects.create(
                            data=data_classe,
                            hora_inici=hora_defecte,
                            durada_minuts=durada,
                            professor=profe,
                            comentaris=comentari,
                        )
                        classe.alumnes.add(alumne)
                        stats["classes_creades"] += 1

                        minuts_fets_per_alumne[alumne.id] += durada
                        if (
                            alumne.id not in ultima_data_classe_alumne
                            or data_classe > ultima_data_classe_alumne[alumne.id]
                        ):
                            ultima_data_classe_alumne[alumne.id] = data_classe

                # 4. Ajust de saldo inicial a 0 per alumne amb classes
                for alumne_id, total_minuts in minuts_fets_per_alumne.items():
                    if total_minuts <= 0:
                        continue
                    hores_ajust = (Decimal(total_minuts) / Decimal("60")).quantize(Decimal("0.01"))
                    pagament = PagamentAlumne.objects.create(
                        data=ultima_data_classe_alumne.get(alumne_id, date.today()),
                        tipus_pack="ALTRES",
                        hores_pagades=hores_ajust,
                        import_pagat=Decimal("0.00"),
                        metode_pagament="Efectiu",
                        concepte="Ajust saldo inicial migració",
                    )
                    pagament.alumnes.add(alumne_id)
                    stats["ajustaments_creats"] += 1

                if dry_run:
                    raise DryRunRollback()

        except DryRunRollback:
            self.stdout.write(
                self.style.WARNING("DRY-RUN completat: no s'ha guardat res a la base de dades.")
            )

        for clau, valor in stats.items():
            self.stdout.write(f"  - {clau}: {valor}")


class DryRunRollback(Exception):
    pass