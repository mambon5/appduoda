# 📘 Projecte Escola — Gestió d’Alumnes, Professors i Classes

Aplicació web per gestionar les classes, alumnes i professors d'una escola, construïda amb **Python (Django)** i **MySQL**.

Aquesta aplicació permet portar un control exhaustiu dels pagaments dels alumnes, el registre de les classes realitzades i els pagaments als professors.

---

## 🏗️ Estructura del Projecte

L'aplicació segueix l'arquitectura estàndard de Django:

```text
appduoda/
├── appduoda/           # Configuració global del projecte
│   ├── settings.py     # Configuració (DB, Apps, Middleware)
│   └── urls.py         # Rutes principals
├── gestio/              # Aplicació de gestió (Lògica de negoci)
│   ├── models.py       # Definició de dades (Alumne, Professor, Classe, Pagaments)
│   ├── admin.py        # Configuració del Panell d'Administració
│   └── migrations/     # Historial de canvis a la Base de Dades
├── venv/               # Entorn virtual de Python
├── manage.py           # Gestor de comandes de Django
└── .env                # Fitxer de configuració de variables d'entorn
```

---

## 🚀 Com executar en un servidor

### 1. Preparació de l'entorn
Si encara no ho has fet, clona el repositori i crea l'entorn virtual:
```bash
python3 -m venv venv
source venv/bin/activate
pip install django pymysql cryptography reportlab
```

### 2. Configuració de la Base de Dades
Assegura't de tenir un fitxer `.env` a l'arrel amb les credencials:
```env
DB_NAME=appceduoda
DB_USER=duoda_admin
DB_PASSWORD=xxxx
DB_HOST=localhost
```

### 3. Aplicar canvis i crear usuari
Executa les migracions per crear les taules a MySQL i crea el teu usuari d'accés:
```bash
python3 manage.py migrate
python3 manage.py createsuperuser
```

### 4. Execució en desenvolupament
Per treballar localment:
```bash
python3 manage.py runserver
```
Això obrirà l'app a `http://127.0.0.1:8000/`.

### 5. Execució en un servidor (producció bàsica)
Si vols que l'app sigui accessible des d'altres ordinadors:
```bash
python3 manage.py runserver 0.0.0.0:8000
```
*Nota: Per a producció real es recomana utilitzar Gunicorn + Nginx.*

---

## 🛠️ Com funciona l'aplicació

L'aplicació combina el **Panell Web** (per a professors i gestió diària) amb el **Panell d'Administració** (`/admin/`). Per seguretat, les pantalles i botons de registre només són accessibles un cop iniciada la sessió.

### 👨‍🏫 Què es pot fer com a Professor
Un cop registrat (amb verificació per correu a `/registro/`) i loguejat a `/login/` (amb opció de mantenir la sessió guardada al dispositiu i recuperació de contrasenya a `/password-reset/`):
- **Registrar, editar i eliminar classes (`/dashboard/`)**: anotar les classes fetes indicant un o diversos alumnes assistents, data, hora d'inici, durada i comentaris, i consultar l'historial amb el cobrament calculat automàticament segons els trams de preu per nombre d'alumnes. També es poden editar o eliminar les pròpies classes en cas d'error.
- **Registrar i editar alumnes (`/registro-alumne/`, `/alumnes/`)**: donar d'alta nous alumnes amb el seu curs escolar, matèries, centre i dades del pare/mare/tutor, així com consultar el llistat (amb cercador i saldo d'hores) i editar-ne les dades.
- **Historial de canvis (`/canvis/`)**: qualsevol edició o eliminació d'alumnes, classes o pagaments queda registrada amb la data, l'usuari responsable i els valors anteriors/nous (conservant tots els valors inicials si s'elimina un registre).

### 🛡️ Administració i Liquidacions (`is_staff` / Admin)
- **Registrar pagaments d'alumnes (`/pagament-pares/`)**: exclusiu per a administradors; permet anotar, editar i eliminar cobraments (Efectiu, Transferència o Bizum) per packs d'hores (4h, 8h, 12h o personalitzat) per a un o diversos alumnes (ex. germans), comptant com a **ingrés**.
- **Registrar salaris a professors (`/pagaments-professors/`)**: permet anotar, editar i eliminar pagaments de salari a cada professor, comptant com a **despesa**.
- **Registrar despeses del negoci (`/despeses/`)**: permet anotar, editar i eliminar despeses de funcionament (lloguer, aigua/llum, material, etc.), indicant si són **recurrents o puntuals** i si tenen **factura o no**, comptant també com a **despesa de l'empresa** a les liquidacions.
- **Liquidacions i exportació a PDF (`/liquidacio/`, `/liquidacio/pdf/`)**: quadre amb el resum d'ingressos vs. despeses (salaris + despeses del negoci), liquidació individual per professor (segons les seves tarifes pròpies, hores fetes, salari meritat, pagat i pendent), recaudacions i desglossament filtrable **per mes i per setmana**, amb descàrrega directa en **PDF**.
- **Gestió de permisos d'administrador (`es_admin`)**: des del quadre de liquidacions o des de `/admin/`, un administrador pot marcar o desmarcar qualsevol professor com a administrador (`es_admin` sincronitzat amb `is_staff`) perquè tingui accés complet a les funcions d'administració web.
- **Panell d'Administració (`/admin/`)**: gestió i filtratge complet d'alumnes (amb saldo d'hores pagades vs. fetes), professors (trams de preus i rol d'administrador), matèries, classes, pagaments i registre de canvis (auditat automàticament).
- L'administrador configurat a `.env` (`Django_Admin`) també té perfil de professor per poder registrar classes.

---

## 5. Com integrar les classes i alumnes d'una altra base de dades

La forma més neta i segura és crear una comanda de gestió de Django (ex. python manage.py importar_dades_antigues fitxer.csv) que llegeixi les dades antigues i les mapegi de manera idempotent (sense duplicats) als models Alumne, Professor i Classe (i PagamentAlumne si n'hi ha).

Per preparar-te l'script d'importació exacte, necessito que em passis aquesta informació de la base de dades antiga:

1. Format o motor: És un arxiu Excel/CSV, un dump SQL (MySQL/SQLite/PostgreSQL), o un JSON? (Pots adjuntar una mostra anonimitzada amb 3–5 files de cada taula).
2. Estructura / columnes dels Alumnes: Quins camps tens (nom, cognoms, curs —i amb quin format, ex. "1r ESO" vs "1ESO"—, telèfon, nom/correu dels pares, matèries, hores pagades o saldo inicial).
3. Estructura / columnes de les Classes: Com s'indica la data, hora d'inici, durada (en minuts o hores), professor, i com s'enllacen els alumnes (un alumne per fila o múltiples alumnes en una mateixa classe).
4. Professors: Els professors de la BD antiga ja existeixen a l'app nova o també s'han de crear, i com es relacionen (per nom complet, email o ID)?

### descriure totes les taules antigues:

USar la comanda de mysql:

mysql -u EL_TEU_USUARI -p -e "SHOW TABLES;" database | tail -n +2 | while read taula; do
  echo "=== $taula ==="
  mysql -u EL_TEU_USUARI -p -e "DESCRIBE \`$taula\`;" database
done

### regles migracio old bbdd to new:

Regles de migracio epr resoldre conflictes al migrar dades de l'antiga bbdd a la nova:

    Nom i cognoms (Alumne i Professor): primera paraula a nom i la resta a cognoms (si només hi ha una paraula, cognoms="").

    curs (Alumne): '1ESO' per defecte.

    hora_inici (Classe): 17:00:00 (5 PM) per defecte.

    email: posar el de l'origen o na@gmail.com per defecte (i després anar-lo refinant des de l'aplicació).

    Saldo a 0: com que al teu models.py el saldo_hores es calcula a partir de PagamentAlumne i Classe (total_hores_pagades - total_hores_fetes), per fer que el saldo inicial de cada alumne quedi a 0.0 tot i haver importat les classes antigues, l'script pot crear per a cada alumne amb hores fetes un PagamentAlumne d'ajust inicial per la mateixa quantitat d'hores (per exemple amb import_pagat=Decimal('0.00') i concepte "Ajust saldo inicial migració"). Així total_hores_pagades == total_hores_fetes i saldo_hores queda a 0.0 sense inventar diners cobrats.

    Camps ignorats: desplaçament, cafe, pagada_by_client, pagada_to_profe, paga_hora, profe_hora i data_inici no es migren.

    Usuaris dels professors (User): sí, es pot crear un User per defecte (amb username únic, per exemple l'acrònim o email, i contrasenya no usable / aleatòria amb set_unusable_password() si no han d'entrar encara, o una contrasenya temporal) i vincular-lo a Professor.user. Si posen un email real, podran fer servir el flux de recuperació/canvi de contrasenya de Django i completar el seu perfil.

## llistar sense omplenar la terminal de merda

tree -a -I ".git|venv"


## ⚙️ Manteniment

Si afegeixes nous camps als models:
1. Edita `gestio/models.py`.
2. Executa `python manage.py makemigrations`.
3. Executa `python manage.py migrate`.

---

## 🧾 Llicència
Projecte intern de gestió per a CE Duoda.

## Esborrar migracion

Sí, en desenvolupament / proves ho pots fer i sol ser molt ràpid, però cal tenir en compte una cosa important: si només esborres els arxius de migració i fas makemigrations + migrate sobre una base de dades ja existent, Django dirà que les taules ja existeixen i fallarà.

Per fer-ho net de 0 en MySQL, el camí ràpid és:

    Esborrar els arxius de migració de gestio (excepte __init__.py):
    Bash

    rm gestio/migrations/00*.py

    (Revisa abans 0002_admin_professor_profile.py si volies conservar la creació del perfil de l'admin del .env, o bé crea'l des de la vista/shell.)

    Buidar/reiniciar la base de dades MySQL (perquè les taules es creïn de nou segons els models.py actuals):
    Bash

    mysql -u usuari -p -e "DROP DATABASE nom_bd; CREATE DATABASE nom_bd CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"

    (Si no vols esborrar tota la BD, pots esborrar manualment les taules de l'app gestio i la fila gestio de django_migrations.)

    Crear les migracions de zero i aplicar-les:
    Bash

    python3 manage.py makemigrations
    python3 manage.py migrate

    Tornar a crear el superusuari (si has esborrat la BD):
    Bash

    python3 manage.py createsuperuser

# 1. Engegar MySQL (si està aturat)
sudo systemctl start mysql

python manage.py migrate

# 3. Crear les matèries inicials (Matemàtiques, Física, Química, Anglès, etc.)
python manage.py crear_materies