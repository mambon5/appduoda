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
pip install django pymysql cryptography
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
- **Registrar classes (`/dashboard/`)**: anotar les classes fetes indicant un o diversos alumnes assistents, data, hora d'inici, durada i comentaris, i consultar l'historial amb el cobrament calculat automàticament segons els trams de preu per nombre d'alumnes.
- **Registrar alumnes (`/registro-alumne/`)**: donar d'alta nous alumnes amb el seu curs escolar, matèries, centre i dades del pare/mare/tutor (amb verificació per correu si s'indica l'email del tutor).
- **Registrar pagaments d'alumnes (`/pagament-pares/`)**: anotar cobraments (Efectiu, Transferència o Bizum) per packs d'hores (4h, 8h, 12h o personalitzat) per a un o diversos alumnes (ex. germans), sumant hores al seu saldo i registrant el professor com a recaudador.

### 🛡️ Administració i Liquidacions (`is_staff` / Admin)
- **Liquidació mensual (`/liquidacio/`)**: resum d'ingressos per recaudador, import meritat/pagat/pendent de cada professor i marge net de l'acadèmia.
- **Panell d'Administració (`/admin/`)**: gestió i filtratge complet d'alumnes (amb saldo d'hores pagades vs. fetes), professors (trams de preus), matèries, classes i pagaments tant d'alumnes com a professors.
- L'administrador configurat a `.env` (`Django_Admin`) també té perfil de professor per poder registrar classes.

---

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