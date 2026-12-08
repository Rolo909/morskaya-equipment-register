import os

from waitress import serve


def main():
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.team_settings"

    from django.core.wsgi import get_wsgi_application

    serve(
        get_wsgi_application(),
        listen="127.0.0.1:8000",
        trusted_proxy="127.0.0.1",
        trusted_proxy_headers={"x-forwarded-proto"},
        clear_untrusted_proxy_headers=True,
        max_request_body_size=60 * 1024 * 1024,
    )


if __name__ == "__main__":
    main()
