from io import BytesIO
from ipaddress import ip_address
from urllib.parse import urlsplit

import qrcode
from django.conf import settings
from django.urls import reverse


def equipment_link(request, pk):
    path = reverse("equipment_detail", args=[pk])
    if settings.EQUIPMENT_PUBLIC_ORIGIN:
        return settings.EQUIPMENT_PUBLIC_ORIGIN + path
    return request.build_absolute_uri(path)


def is_loopback_link(link):
    host = urlsplit(link).hostname
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


def qr_png(link):
    code = qrcode.QRCode(box_size=8, border=4)
    code.add_data(link)
    with BytesIO() as output:
        code.make_image(fill_color="black", back_color="white").save(output, format="PNG")
        return output.getvalue()
