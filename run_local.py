import argparse
import errno
import os
import sys
import webbrowser
from pathlib import Path
from threading import Thread


ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1"
DEFAULT_PORT = 8000


def create_local_server(application):
    from waitress import create_server

    options = {"host": HOST, "max_request_body_size": 60 * 1024 * 1024}
    try:
        return create_server(application, port=DEFAULT_PORT, **options)
    except OSError as error:
        if error.errno not in (errno.EADDRINUSE, errno.EACCES):
            raise
        return create_server(application, port=0, **options)


def main():
    parser = argparse.ArgumentParser(description="Запустить реестр на этом компьютере.")
    parser.add_argument("--no-browser", action="store_true", help="Не открывать браузер автоматически.")
    args = parser.parse_args()

    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
    os.environ["EQUIPMENT_PUBLIC_ORIGIN"] = ""

    from django.contrib.staticfiles.handlers import StaticFilesHandler
    from django.core.management import call_command
    from django.core.wsgi import get_wsgi_application

    print("Подготовка реестра...", flush=True)
    application = StaticFilesHandler(get_wsgi_application())
    call_command("migrate", interactive=False, verbosity=0)

    server = create_local_server(application)
    url = f"http://{HOST}:{server.effective_port}/"
    print(f"Реестр открыт по адресу {url}", flush=True)
    print("Оставьте это окно открытым. Для остановки нажмите Ctrl+C.", flush=True)
    if not args.no_browser:
        Thread(target=webbrowser.open, args=(url,), daemon=True).start()

    try:
        server.run()
    finally:
        server.close()


if __name__ == "__main__":
    main()
