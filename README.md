# Станция Морская — реестр оборудования

## Локальный запуск

Требуется Python 3.12. Выполните команды из корня проекта.

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

macOS и Linux:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver 127.0.0.1:8000
```

Откройте [локальную страницу](http://127.0.0.1:8000/). Файл базы `db.sqlite3` создаётся в корне проекта при применении миграций.
