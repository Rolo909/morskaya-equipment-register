from io import BytesIO

from django.core.exceptions import ValidationError
from PIL import Image, ImageOps


MAX_PHOTOS = 6
MAX_PHOTO_MB = 8
MAX_PHOTO_PIXELS = 32_000_000
MAX_PHOTO_SIDE = 1600
PHOTO_FORMATS = ("JPEG", "PNG", "WEBP")


def prepare_photo(upload):
    if upload.size > MAX_PHOTO_MB * 1024 * 1024:
        raise ValidationError(
            "%(name)s превышает %(limit)s МБ.",
            params={"name": upload.name, "limit": MAX_PHOTO_MB},
        )

    try:
        with Image.open(upload, formats=PHOTO_FORMATS) as image:
            if image.width * image.height > MAX_PHOTO_PIXELS:
                raise ValidationError(
                    "%(name)s превышает 32 мегапикселя.", params={"name": upload.name}
                )

            ImageOps.exif_transpose(image, in_place=True)
            image.thumbnail((MAX_PHOTO_SIDE, MAX_PHOTO_SIDE))
            rgba = image.convert("RGBA")
            clean_image = Image.new("RGB", rgba.size, "white")
            clean_image.paste(rgba, mask=rgba.getchannel("A"))
            with BytesIO() as output:
                clean_image.save(output, format="JPEG", quality=85)
                return output.getvalue()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise ValidationError(
            "%(name)s не удалось открыть как JPEG, PNG или WebP.",
            params={"name": upload.name},
        ) from error
