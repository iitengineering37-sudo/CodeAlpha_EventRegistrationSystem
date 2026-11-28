from datetime import timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from events.models import Event, EventRegistration
from events.services import register_for_event

User = get_user_model()
PAYLOAD = {"full_name": "Asha Patil", "email": "asha@example.com", "phone": "9876543210"}


def make_event(title="API Event", days=10, capacity=2):
    when = timezone.localtime() + timedelta(days=days)
    return Event.objects.create(
        title=title, description="d", date=when.date(), time=when.time().replace(microsecond=0),
        venue="Lab", category="workshop", capacity=capacity, registration_deadline=when - timedelta(days=1),
    )


class ApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user("asha", "a@example.com", "pw-Str0ng!pass")
        self.other = User.objects.create_user("ravi", "r@example.com", "pw-Str0ng!pass")
        self.event = make_event()

    def test_health(self):
        response = self.client.get(reverse("api:health"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "database": "ok"})

    def test_events_list_and_detail_are_public_json(self):
        response = self.client.get(reverse("api:events"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertEqual(response.json()[0]["title"], "API Event")
        self.assertEqual(response.json()[0]["available_seats"], 2)
        detail = self.client.get(reverse("api:event-detail", args=[self.event.pk]))
        self.assertEqual(detail.json()["id"], self.event.pk)
        self.assertEqual(self.client.get(reverse("api:event-detail", args=[9999])).status_code, 404)

    def test_private_endpoints_require_authentication(self):
        self.assertIn(self.client.post(reverse("api:register"), {}).status_code, (401, 403))
        self.assertIn(self.client.get(reverse("api:my-registrations")).status_code, (401, 403))
        self.assertIn(self.client.post(reverse("api:cancel", args=[1])).status_code, (401, 403))

    def test_register_success(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(reverse("api:register"), {"event": self.event.pk, **PAYLOAD}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "confirmed")
        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 1)

    def test_register_validation_errors(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(reverse("api:register"), {"event": self.event.pk, **PAYLOAD, "phone": "12"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("phone", response.json())
        response = self.client.post(reverse("api:register"), {"event": self.event.pk}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_register_unknown_event_404(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(reverse("api:register"), {"event": 9999, **PAYLOAD}, format="json")
        self.assertEqual(response.status_code, 404)

    def test_duplicate_and_full_return_409(self):
        self.client.force_authenticate(self.user)
        body = {"event": self.event.pk, **PAYLOAD}
        self.assertEqual(self.client.post(reverse("api:register"), body, format="json").status_code, 201)
        dup = self.client.post(reverse("api:register"), body, format="json")
        self.assertEqual(dup.status_code, 409)
        self.assertEqual(dup.json()["code"], "duplicate")
        register_for_event(self.other, self.event.pk, **PAYLOAD)
        third = User.objects.create_user("third", "t@example.com", "pw")
        self.client.force_authenticate(third)
        full = self.client.post(reverse("api:register"), body, format="json")
        self.assertEqual(full.status_code, 409)
        self.assertEqual(full.json()["code"], "full")

    def test_deadline_passed_returns_400(self):
        self.event.registration_deadline = timezone.now() - timedelta(hours=1)
        self.event.save()
        self.client.force_authenticate(self.user)
        response = self.client.post(reverse("api:register"), {"event": self.event.pk, **PAYLOAD}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_my_registrations_only_returns_own(self):
        register_for_event(self.user, self.event.pk, **PAYLOAD)
        register_for_event(self.other, self.event.pk, **PAYLOAD)
        self.client.force_authenticate(self.user)
        data = self.client.get(reverse("api:my-registrations")).json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["event"]["id"], self.event.pk)

    def test_cancel_own_registration(self):
        reg = register_for_event(self.user, self.event.pk, **PAYLOAD)
        self.client.force_authenticate(self.user)
        response = self.client.post(reverse("api:cancel", args=[reg.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "cancelled")
        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 2)
        again = self.client.post(reverse("api:cancel", args=[reg.pk]))
        self.assertEqual(again.status_code, 400)

    def test_cannot_cancel_another_users_registration(self):
        reg = register_for_event(self.other, self.event.pk, **PAYLOAD)
        self.client.force_authenticate(self.user)
        response = self.client.post(reverse("api:cancel", args=[reg.pk]))
        self.assertEqual(response.status_code, 404)
        reg.refresh_from_db()
        self.assertEqual(reg.status, EventRegistration.Status.CONFIRMED)
