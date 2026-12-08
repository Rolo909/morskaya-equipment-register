from django.contrib.auth import get_user_model
from django.test import Client, TestCase, modify_settings, override_settings
from django.urls import reverse

from .models import Equipment, EquipmentPhoto
from .services import save_equipment


@override_settings(ROOT_URLCONF="config.team_urls", EQUIPMENT_TEAM_MODE=True, OPEN_METEO_API_KEY="")
@modify_settings(MIDDLEWARE={"append": "django.contrib.auth.middleware.LoginRequiredMiddleware"})
class TeamAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = "synthetic-password-for-team-tests"
        cls.member = get_user_model().objects.create_user(
            username="demo-employee", password=cls.password
        )
        cls.equipment = save_equipment(
            Equipment(
                name="Проверочный насос", model="ЦН-40", inventory_number="0001-А",
                location="Насосная", responsible="Дежурный инженер", status="working",
            ),
            revision=None, new_photos=(), remove_photo_ids=(),
        )
        cls.photo = EquipmentPhoto.objects.create(equipment=cls.equipment, image=b"test-image")

    def test_guest_must_sign_in_to_read_any_registry_resource(self):
        for name, args in (
            ("home", ()), ("rostov_weather", ()), ("equipment_create", ()),
            ("equipment_detail", (self.equipment.pk,)), ("equipment_edit", (self.equipment.pk,)),
            ("equipment_status", (self.equipment.pk,)), ("equipment_label", (self.equipment.pk,)),
            ("equipment_qr", (self.equipment.pk,)), ("equipment_photo", (self.photo.pk,)),
        ):
            with self.subTest(route=name):
                url = reverse(name, args=args)

                response = self.client.get(url)

                self.assertRedirects(response, reverse("login") + "?next=" + url, fetch_redirect_response=False)

    def test_signing_in_from_a_qr_link_returns_employee_to_the_card(self):
        destination = reverse("equipment_detail", args=[self.equipment.pk])
        login = self.client.get(destination, follow=True)
        self.assertContains(login, "Вход в реестр")

        response = self.client.post(reverse("login"), {
            "username": self.member.username, "password": self.password, "next": destination,
        }, follow=True)

        self.assertRedirects(response, destination)
        self.assertContains(response, self.equipment.name)
        self.assertEqual(self.client.get(reverse("equipment_qr", args=[self.equipment.pk])).status_code, 200)

    def test_employee_can_change_equipment_but_cannot_manage_user_accounts(self):
        self.client.force_login(self.member)
        admin = reverse("admin:index")

        response = self.client.post(reverse("equipment_status", args=[self.equipment.pk]), {
            "revision": self.equipment.version, "status": "broken", "comment": "Требуется осмотр.",
        })

        self.assertRedirects(response, reverse("equipment_detail", args=[self.equipment.pk]))
        self.equipment.refresh_from_db()
        self.assertEqual(self.equipment.status, "broken")
        self.assertEqual(self.client.get(admin).status_code, 302)

    def test_sign_out_requires_post_and_closes_registry_access(self):
        self.client.force_login(self.member)

        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, reverse("login"))
        self.assertEqual(self.client.get(reverse("home")).status_code, 302)

    def test_member_without_weather_key_can_still_use_the_registry(self):
        self.client.force_login(self.member)

        response = self.client.get(reverse("home"))

        self.assertContains(response, self.equipment.name)
        self.assertContains(response, "Данные о погоде от")
        self.assertNotContains(response, "Оценка Open-Meteo")
        self.assertEqual(self.client.get(reverse("rostov_weather")).json(), {"status": "unavailable"})

    def test_signed_in_member_still_needs_csrf_token_to_update_status(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.member)

        response = browser.post(reverse("equipment_status", args=[self.equipment.pk]), {
            "revision": self.equipment.version, "status": "broken",
        })

        self.assertEqual(response.status_code, 403)
        self.equipment.refresh_from_db()
        self.assertEqual(self.equipment.status, "working")
