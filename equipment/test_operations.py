from datetime import timedelta
from io import BytesIO

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .models import Equipment, EquipmentStatus
from .services import save_equipment, update_equipment_status


class EquipmentOperationsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.equipment = cls.create_equipment("0001-А")

    @staticmethod
    def create_equipment(number, status=EquipmentStatus.WORKING):
        equipment = Equipment(
            name="Циркуляционный насос", model="ЦН-40", inventory_number=number,
            location="Насосная", responsible="Дежурный инженер", status=status,
        )
        return save_equipment(equipment, revision=None, new_photos=(), remove_photo_ids=())

    def quick_status(self, equipped, status, comment=""):
        return self.client.post(reverse("equipment_status", args=[equipped.pk]), {
            "status": status, "revision": equipped.version, "comment": comment,
        })

    def test_quick_report_appears_in_queue_and_history(self):
        equipment = self.equipment
        comment = "Насос отключён, течёт соединение."

        response = self.quick_status(equipment, EquipmentStatus.BROKEN, comment)

        detail_url = reverse("equipment_detail", args=[equipment.pk])
        self.assertRedirects(response, detail_url)
        self.assertContains(self.client.get(detail_url), comment)
        queue = self.client.get(reverse("home"), {"status": EquipmentStatus.BROKEN})
        self.assertContains(queue, comment)
        self.assertEqual(list(queue.context["page"]), [equipment])
        self.assertEqual(equipment.status_changes.first().previous_status, EquipmentStatus.WORKING)

    def test_restoring_equipment_removes_it_from_queue_without_losing_comments(self):
        equipment = self.equipment
        self.quick_status(equipment, EquipmentStatus.BROKEN, "Течь устранена после осмотра.")
        equipment.refresh_from_db()

        response = self.quick_status(equipment, EquipmentStatus.WORKING)

        self.assertRedirects(response, reverse("equipment_detail", args=[equipment.pk]))
        queue = self.client.get(reverse("home"), {"status": EquipmentStatus.BROKEN})
        self.assertEqual(list(queue.context["page"]), [])
        self.assertContains(queue, "Открытых неисправностей нет.")
        self.assertEqual(equipment.status_changes.count(), 3)
        self.assertEqual(equipment.status_changes.all()[1].comment, "Течь устранена после осмотра.")

    def test_quick_status_does_not_overwrite_a_newer_card_version(self):
        equipment = self.equipment
        update_equipment_status(
            equipment.pk, revision=equipment.version, status=EquipmentStatus.BROKEN, comment="Первый отчёт"
        )

        response = self.quick_status(equipment, EquipmentStatus.WORKING, "Устаревшая форма")

        self.assertEqual(response.status_code, 409)
        equipment.refresh_from_db()
        self.assertEqual(equipment.status, EquipmentStatus.BROKEN)
        self.assertEqual(equipment.status_changes.count(), 2)

    def test_quick_status_rejects_an_oversized_comment(self):
        equipment = self.equipment

        response = self.quick_status(equipment, EquipmentStatus.BROKEN, "а" * 301)

        self.assertTrue(response.context["form"].has_error("comment", "max_length"))
        equipment.refresh_from_db()
        self.assertEqual(equipment.status, EquipmentStatus.WORKING)
        self.assertEqual(equipment.status_changes.count(), 1)

    def test_queue_orders_by_current_incident_and_uses_its_comment(self):
        newest = self.equipment
        older = self.create_equipment("0002-А", EquipmentStatus.BROKEN)
        now = timezone.now()
        older.status_changes.update(changed_at=now - timedelta(days=2))
        self.quick_status(newest, EquipmentStatus.BROKEN, "Старый отчёт")
        newest.status_changes.filter(new_status=EquipmentStatus.BROKEN).update(
            changed_at=now - timedelta(days=3)
        )
        newest.refresh_from_db()
        self.quick_status(newest, EquipmentStatus.WORKING)
        newest.refresh_from_db()
        self.quick_status(newest, EquipmentStatus.BROKEN, "Новый отчёт")

        queue = self.client.get(reverse("home"), {"status": EquipmentStatus.BROKEN})

        self.assertEqual(list(queue.context["page"]), [older, newest])
        self.assertContains(queue, "Новый отчёт")
        self.assertNotContains(queue, "Старый отчёт")

    def test_normal_edit_puts_equipment_in_the_same_queue(self):
        equipment = self.equipment

        self.client.post(reverse("equipment_edit", args=[equipment.pk]), {
            "name": equipment.name, "model": equipment.model, "location": equipment.location,
            "inventory_number": equipment.inventory_number, "responsible": equipment.responsible,
            "status": EquipmentStatus.BROKEN, "revision": equipment.version,
        })
        queue = self.client.get(reverse("home"), {"status": EquipmentStatus.BROKEN})

        item = queue.context["page"][0]
        self.assertEqual(item.pk, equipment.pk)
        self.assertEqual(item.issue_started_at, equipment.status_changes.first().changed_at)

    @override_settings(EQUIPMENT_PUBLIC_ORIGIN="https://registry.example.test:8443")
    def test_label_uses_configured_card_address_and_returns_a_valid_png(self):
        label = self.client.get(reverse("equipment_label", args=[self.equipment.pk]))
        png = self.client.get(reverse("equipment_qr", args=[self.equipment.pk]))

        self.assertEqual(
            label.context["card_link"], f"https://registry.example.test:8443/equipment/{self.equipment.pk}/"
        )
        self.assertContains(label, self.equipment.inventory_number)
        self.assertFalse(label.context["loopback_link"])
        self.assertEqual(png.headers["Content-Type"], "image/png")
        with Image.open(BytesIO(png.content)) as image:
            self.assertEqual(image.format, "PNG")
            self.assertEqual(image.width, image.height)
            image.verify()

    @override_settings(EQUIPMENT_PUBLIC_ORIGIN="")
    def test_local_label_warns_that_the_address_is_only_for_this_computer(self):
        label = self.client.get(reverse("equipment_label", args=[self.equipment.pk]), headers={"host": "127.0.0.1"})
        missing = self.client.get(reverse("equipment_qr", args=[self.equipment.pk + 1]))

        self.assertTrue(label.context["loopback_link"])
        self.assertContains(label, "Эта ссылка открывается на компьютере с реестром.")
        self.assertEqual(missing.status_code, 404)

    def test_resubmitting_same_status_with_current_revision_does_not_add_history(self):
        equipment = self.equipment

        response = self.quick_status(equipment, EquipmentStatus.WORKING, "Повторная отметка")

        self.assertRedirects(response, reverse("equipment_detail", args=[equipment.pk]))
        self.assertEqual(equipment.status_changes.count(), 1)

    @override_settings(EQUIPMENT_PUBLIC_ORIGIN="http://registry.localhost:8000")
    def test_localhost_subdomain_also_shows_local_scan_warning(self):
        response = self.client.get(reverse("equipment_label", args=[self.equipment.pk]))

        self.assertTrue(response.context["loopback_link"])
        self.assertContains(response, "Эта ссылка открывается на компьютере с реестром.")
