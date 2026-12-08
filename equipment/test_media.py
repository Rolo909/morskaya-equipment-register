from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from .images import MAX_PHOTO_MB, MAX_PHOTOS
from .models import Equipment


def uploaded_image(format="PNG", *, size=(20, 12), exif=None):
    with BytesIO() as data:
        image = Image.new("RGB", size, "blue")
        options = {"exif": exif} if exif is not None else {}
        image.save(data, format=format, **options)
        return SimpleUploadedFile(f"sample.{format.lower()}", data.getvalue())


class EquipmentMediaTests(TestCase):
    def post_card(self, photos):
        return self.client.post(reverse("equipment_create"), {
            "name": "Проверочный насос",
            "model": "ЦН-40",
            "location": "Насосная",
            "inventory_number": "0001-А",
            "responsible": "Дежурный инженер",
            "status": "working",
            "photos": photos,
        })

    def test_jpeg_png_and_webp_are_supported_in_the_same_upload(self):
        photos = [uploaded_image(format) for format in ("JPEG", "PNG", "WEBP")]

        response = self.post_card(photos)

        self.assertEqual(response.status_code, 302)
        equipment = Equipment.objects.get()
        self.assertEqual(equipment.photos.count(), 3)
        for photo in equipment.photos.all():
            with self.subTest(photo=photo.pk):
                with Image.open(BytesIO(photo.image)) as image:
                    self.assertEqual(image.format, "JPEG")
                    image.verify()

    def test_photo_orientation_is_applied_and_metadata_is_removed(self):
        exif = Image.Exif()
        exif[274] = 6
        exif[270] = "Описание исходного снимка"

        self.post_card([uploaded_image("JPEG", size=(2000, 1000), exif=exif)])

        image_data = Equipment.objects.get().photos.get().image
        with Image.open(BytesIO(image_data)) as image:
            self.assertEqual(image.size, (800, 1600))
            self.assertFalse(image.getexif())

    def test_oversized_photo_shows_error_without_creating_card(self):
        oversized = SimpleUploadedFile("large.png", b"0" * (MAX_PHOTO_MB * 1024 * 1024 + 1))

        response = self.post_card([oversized])

        self.assertContains(response, f"large.png превышает {MAX_PHOTO_MB} МБ.")
        self.assertFalse(Equipment.objects.exists())

    def test_too_many_photos_in_single_request_are_rejected(self):
        photos = [uploaded_image() for _ in range(MAX_PHOTOS + 1)]

        response = self.post_card(photos)

        self.assertContains(response, f"Можно выбрать до {MAX_PHOTOS} фото.")
        self.assertFalse(Equipment.objects.exists())

    def test_decoded_pixel_limit_rejects_high_resolution_header(self):
        photo = uploaded_image(size=(5657, 5657))

        response = self.post_card([photo])

        self.assertContains(response, "sample.png превышает 32 мегапикселя.")
        self.assertFalse(Equipment.objects.exists())
