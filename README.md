# MechanicFlow

MechanicFlow is a Django vehicle-service management application for customers, mechanics, and administrators. It uses SQLite by default, so it runs locally without a separate database server.

## Quick start on Windows PowerShell

After extracting the ZIP, enter the folder that directly contains both `manage.py` and `requirements.txt`. Do not run the commands from the parent download folder or from `vehicleapp\templates`.

```powershell
cd G:\MechanicFlow_Complete
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r .\requirements.txt
python .\manage.py check
python .\manage.py migrate
python .\manage.py seed_demo
python .\manage.py runserver
```

Alternatively, from the extracted project root, run:

```powershell
.\setup_windows.ps1
```

Open `http://127.0.0.1:8000/` in your browser. The migration command creates `db.sqlite3` in the project root.

If PowerShell blocks activation, run PowerShell as the current user and execute:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Then activate the environment again.

## Linux or macOS

```bash
cd /path/to/vehicleapp
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

## Demo accounts

After `seed_demo`, use these accounts:

| Role | Username | Password |
|---|---|---|
| Customer | `customer` | `Customer@123` |
| Mechanic | `mechanic` | `Mechanic@123` |
| Administrator | `admin` | `Admin@123` |

Change these passwords before using the application outside local development.

## Project structure

The clean project root contains `manage.py`, `requirements.txt`, `db.sqlite3`, `mechanicflow\`, `vehicleapp\`, `README.md`, `setup_windows.ps1`, and `run_windows.bat`. Temporary Python caches, virtual environments, generated logs, and diagnostic archives are excluded from the delivery ZIP.

## Useful commands

```bash
python manage.py check
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

The Django admin is available at `http://127.0.0.1:8000/admin/`.
