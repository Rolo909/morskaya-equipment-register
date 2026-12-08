from io import BytesIO
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from .models import Equipment, EquipmentStatus, StatusChange


def photo_upload():
    with BytesIO() as data:
        Image.new("RGB", (20, 12), "blue").save(data, format="PNG")
        return SimpleUploadedFile("photo.png", data.getvalue(), content_type="image/png")


class EquipmentCardTests(TestCase):
    def setUp(self):
        self.fields = {
            "name": "Циркуляционный насос",
            "model": "ЦН-40",
            "location": "Насосная",
            "inventory_number": "0007-А",
            "responsible": "Дежурный инженер",
            "status": EquipmentStatus.WORKING,
        }
        self.create_url = reverse("equipment_create")

    def create_equipment(self, **overrides):
        self.client.post(self.create_url, {**self.fields, **overrides})
        return Equipment.objects.get(inventory_number=overrides.get("inventory_number", "0007-А"))

    def edit_equipment(self, equipment, **overrides):
        return self.client.post(
            reverse("equipment_edit", args=[equipment.pk]),
            {**self.fields, "revision": equipment.version, **overrides},
        )

    def test_create_shows_saved_fields_and_initial_status(self):
        response = self.client.post(self.create_url, self.fields, follow=True)

        self.assertContains(response, "Циркуляционный насос")
        self.assertContains(response, "ЦН-40")
        self.assertContains(response, "Насосная")
        self.assertContains(response, "0007-А")
        self.assertContains(response, "Дежурный инженер")
        self.assertContains(response, "Начальное состояние")
        self.assertContains(response, "Исправно")

    def test_status_change_adds_event_but_editing_model_does_not(self):
        equipment = self.create_equipment()

        self.edit_equipment(equipment, status=EquipmentStatus.BROKEN)
        equipment.refresh_from_db()
        response = self.edit_equipment(equipment, status=EquipmentStatus.BROKEN, model="ЦН-50")

        self.assertRedirects(response, reverse("equipment_detail", args=[equipment.pk]))
        equipment.refresh_from_db()
        self.assertEqual(equipment.model, "ЦН-50")
        self.assertEqual(
            list(equipment.status_changes.values_list("previous_status", "new_status")),
            [(EquipmentStatus.WORKING, EquipmentStatus.BROKEN), ("", EquipmentStatus.WORKING)],
        )

    def test_duplicate_inventory_number_is_rejected_with_field_error(self):
        self.create_equipment()

        response = self.client.post(self.create_url, {**self.fields, "inventory_number": " 0007-а "})

        self.assertFormError(response.context["form"], "inventory_number", "Этот инвентарный номер уже используется.")
        self.assertEqual(Equipment.objects.count(), 1)

    def test_stale_form_cannot_overwrite_current_state(self):
        equipment = self.create_equipment()
        self.edit_equipment(equipment, status=EquipmentStatus.BROKEN)

        response = self.edit_equipment(equipment, model="ЦН-50")

        self.assertContains(response, "Карточка уже изменилась", status_code=409)
        equipment.refresh_from_db()
        self.assertEqual(equipment.status, EquipmentStatus.BROKEN)
        self.assertEqual(equipment.model, "ЦН-40")

    def test_multiple_uploads_are_served_as_jpeg(self):
        equipment = self.create_equipment(photos=[photo_upload(), photo_upload()])

        page = self.client.get(reverse("equipment_detail", args=[equipment.pk]))
        photo_urls = [reverse("equipment_photo", args=[photo.pk]) for photo in equipment.photos.all()]

        self.assertEqual(len(photo_urls), 2)
        for url in photo_urls:
            with self.subTest(url=url):
                self.assertContains(page, url)
                response = self.client.get(url)
                self.assertEqual(response.headers["Content-Type"], "image/jpeg")
                with Image.open(BytesIO(response.content)) as image:
                    self.assertEqual(image.format, "JPEG")

    def test_invalid_upload_leaves_equipment_photos_and_history_unchanged(self):
        equipment = self.create_equipment(photos=[photo_upload()])
        old_photo = equipment.photos.get()
        invalid = SimpleUploadedFile("bad.png", b"invalid image", content_type="image/png")

        response = self.edit_equipment(
            equipment, status=EquipmentStatus.BROKEN,
            photos=[photo_upload(), invalid], remove_photos=[old_photo.pk],
        )

        self.assertContains(response, "bad.png не удалось открыть")
        equipment.refresh_from_db()
        self.assertEqual(equipment.status, EquipmentStatus.WORKING)
        self.assertEqual(list(equipment.photos.values_list("pk", flat=True)), [old_photo.pk])
        self.assertEqual(StatusChange.objects.filter(equipment=equipment).count(), 1)

    def test_failed_history_write_rolls_back_equipment_and_photo_changes(self):
        equipment = self.create_equipment(photos=[photo_upload()])
        old_photo = equipment.photos.get()

        with patch("equipment.services.StatusChange.objects.create", side_effect=IntegrityError):
            with self.assertRaises(IntegrityError):
                self.edit_equipment(
                    equipment,
                    status=EquipmentStatus.BROKEN,
                    photos=[photo_upload()],
                    remove_photos=[old_photo.pk],
                )

        equipment.refresh_from_db()
        self.assertEqual(equipment.status, EquipmentStatus.WORKING)
        self.assertEqual(list(equipment.photos.values_list("pk", flat=True)), [old_photo.pk])
        self.assertEqual(equipment.status_changes.count(), 1)

    def test_edit_can_replace_a_photo_at_the_card_limit(self):
        equipment = self.create_equipment(photos=[photo_upload() for _ in range(6)])
        original_id = equipment.photos.first().pk

        response = self.edit_equipment(equipment, photos=[photo_upload()], remove_photos=[original_id])

        self.assertRedirects(response, reverse("equipment_detail", args=[equipment.pk]))
        self.assertEqual(equipment.photos.count(), 6)
        self.assertFalse(equipment.photos.filter(pk=original_id).exists())

    def test_edit_cannot_add_more_photos_than_card_limit(self):
        equipment = self.create_equipment(photos=[photo_upload() for _ in range(6)])

        response = self.edit_equipment(equipment, photos=[photo_upload()])

        self.assertContains(response, "В карточке может быть не более 6 фото")
        self.assertEqual(equipment.photos.count(), 6)

    def test_edit_cannot_remove_another_cards_photo(self):
        equipment = self.create_equipment()
        other_equipment = self.create_equipment(inventory_number="0008-А", photos=[photo_upload()])
        foreign_photo_id = other_equipment.photos.get().pk

        response = self.edit_equipment(equipment, remove_photos=[foreign_photo_id])

        self.assertTrue(response.context["form"].has_error("remove_photos", "invalid_choice"))
        self.assertTrue(other_equipment.photos.filter(pk=foreign_photo_id).exists())

    def test_edit_page_shows_current_values_and_version(self):
        equipment = self.create_equipment()

        response = self.client.get(reverse("equipment_edit", args=[equipment.pk]))

        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertEqual(form["inventory_number"].value(), equipment.inventory_number)
        self.assertEqual(form["status"].value(), equipment.status)
        self.assertEqual(form["revision"].value(), equipment.version)
