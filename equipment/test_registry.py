from urllib.parse import urlencode

from django.test import TestCase
from django.urls import reverse

from .models import Equipment, EquipmentStatus
from .services import save_equipment


def add_equipment(number, **overrides):
    fields = {
        "name": "Циркуляционный насос",
        "model": "ЦН-40",
        "location": "Насосная",
        "inventory_number": number,
        "responsible": "Дежурный инженер",
        "status": EquipmentStatus.WORKING,
    }
    equipment = Equipment(**{**fields, **overrides})
    return save_equipment(equipment, revision=None, new_photos=(), remove_photo_ids=())


class RegistryTests(TestCase):
    def test_empty_registry_shows_zeroes_and_first_record_prompt(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.context["summary"], {"total": 0, "working": 0, "broken": 0})
        self.assertContains(response, "Добавьте первое оборудование.")

    def test_search_is_case_insensitive_across_all_five_fields(self):
        equipment = add_equipment("0007-А")
        add_equipment("0008", name="Аптечка", model="А-2", location="Склад", responsible="Кладовщик")

        for query in ("  НАСОС ", "цн-40", "0007-а", "НАСОСНАЯ", "ИНЖЕНЕР"):
            with self.subTest(query=query):
                response = self.client.get(reverse("home"), {"q": query})

                self.assertEqual(list(response.context["page"]), [equipment])

    def test_edit_updates_searchable_fields(self):
        equipment = add_equipment("0007-А")

        self.client.post(reverse("equipment_edit", args=[equipment.pk]), {
            "name": equipment.name,
            "model": "Ротор-85",
            "location": equipment.location,
            "inventory_number": equipment.inventory_number,
            "responsible": equipment.responsible,
            "status": equipment.status,
            "revision": equipment.version,
        })

        home = reverse("home")
        self.assertEqual(list(self.client.get(home, {"q": "РОТОР"}).context["page"]), [equipment])
        self.assertEqual(list(self.client.get(home, {"q": "ЦН-40"}).context["page"]), [])

    def test_combined_filters_leave_summary_global(self):
        matching = add_equipment("0007-А", status=EquipmentStatus.BROKEN)
        add_equipment("0008-А")
        add_equipment("0009-А", location="Склад", status=EquipmentStatus.BROKEN)
        add_equipment("0010-А", responsible="Кладовщик", status=EquipmentStatus.BROKEN)
        add_equipment("0011-А", name="Компрессор", status=EquipmentStatus.BROKEN)

        response = self.client.get(reverse("home"), {
            "q": "циркуляционный", "status": "broken",
            "location": "Насосная", "responsible": "Дежурный инженер",
        })

        self.assertEqual(list(response.context["page"]), [matching])
        self.assertEqual(response.context["summary"], {"total": 5, "working": 1, "broken": 4})
        self.assertContains(response, "Найдено: 1")

    def test_summary_reflects_saved_status_change(self):
        equipment = add_equipment("0007-А", status=EquipmentStatus.BROKEN)
        add_equipment("0008-А")
        equipment.status = EquipmentStatus.WORKING

        save_equipment(equipment, revision=equipment.version, new_photos=(), remove_photo_ids=())
        response = self.client.get(reverse("home"))

        self.assertEqual(response.context["summary"], {"total": 2, "working": 2, "broken": 0})

    def test_pagination_keeps_search_and_all_filters(self):
        first = add_equipment("001", name="Насос & фильтр", status=EquipmentStatus.BROKEN)
        for number in range(2, 27):
            newest = add_equipment(f"{number:03d}", name="Насос & фильтр", status=EquipmentStatus.BROKEN)
        add_equipment("027", name="Насос & фильтр")
        criteria = {
            "q": "НАСОС &", "status": "broken",
            "location": "Насосная", "responsible": "Дежурный инженер",
        }
        next_url = "?" + urlencode({**criteria, "page": 2})

        first_page = self.client.get(reverse("home"), criteria)
        second_page = self.client.get(reverse("home") + next_url)

        self.assertEqual(len(first_page.context["page"]), 25)
        self.assertContains(first_page, next_url.replace("&", "&amp;"))
        self.assertEqual(first_page.context["page"][0], first)
        self.assertEqual(list(second_page.context["page"]), [newest])
        self.assertContains(second_page, "Страница 2 из 2")

    def test_no_matches_has_dedicated_feedback_and_reset_action(self):
        add_equipment("0007-А")

        response = self.client.get(reverse("home"), {"q": "Вентилятор"})

        self.assertContains(response, "По заданным условиям ничего не найдено.")
        self.assertContains(response, "Сбросить фильтры")
        self.assertNotContains(response, "Добавьте первое оборудование.")
