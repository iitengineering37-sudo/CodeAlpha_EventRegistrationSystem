from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Event, EventRegistration
from .services import RegistrationError, cancel_registration, register_for_event

User = get_user_model()
PAYLOAD = {"full_name": "Asha Patil", "email": "asha@example.com", "phone": "9876543210"}


def make_event(title="Python Workshop", days=10, capacity=2, deadline_hours_before=24, category="workshop"):
    when = timezone.localtime() + timedelta(days=days)
    return Event.objects.create(
        title=title, description="Learn things.", date=when.date(), time=when.time().replace(microsecond=0),
        venue="Lab 1", category=category, capacity=capacity,
        registration_deadline=when - timedelta(hours=deadline_hours_before),
    )


class EventViewTests(TestCase):
    def setUp(self):
        self.python = make_event("Python Workshop", category="workshop")
        self.ai = make_event("AI Summit", category="summit", days=20)
        self.past = make_event("Old Event", days=-5, deadline_hours_before=48)

    def test_home_page_has_developer_credit(self):
        response = self.client.get(reverse("events:home"))
        self.assertContains(response, "Designed and Developed by Rushikesh Ghodke")
        self.assertContains(response, "IICT, JNEC, MGM UNIVERSITY, Chh-Sambhajinagar, Maharashtra")
        self.assertContains(response, "Discover Events. Register. Participate.")

    def test_listing_shows_only_upcoming(self):
        response = self.client.get(reverse("events:list"))
        self.assertContains(response, "Python Workshop")
        self.assertContains(response, "AI Summit")
        self.assertNotContains(response, "Old Event")

    def test_search_by_name(self):
        response = self.client.get(reverse("events:list"), {"q": "python"})
        self.assertContains(response, "Python Workshop")
        self.assertNotContains(response, "AI Summit")

    def test_filter_by_category(self):
        response = self.client.get(reverse("events:list"), {"category": "summit"})
        self.assertContains(response, "AI Summit")
        self.assertNotContains(response, "Python Workshop")

    def test_detail_page_shows_availability_and_credit(self):
        response = self.client.get(reverse("events:detail", args=[self.python.pk]))
        self.assertContains(response, "2 of 2 seats left")
        self.assertContains(response, "Log in to register")
        self.assertContains(response, "Rushikesh Ghodke")

    def test_unknown_event_gives_custom_404(self):
        with self.settings(DEBUG=False):
            response = self.client.get(reverse("events:detail", args=[9999]))
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "couldn't find that page", status_code=404)
        self.assertContains(response, "Rushikesh Ghodke", status_code=404)

    def test_register_requires_login(self):
        url = reverse("events:register", args=[self.python.pk])
        self.assertRedirects(self.client.get(url), f"{reverse('accounts:login')}?next={url}")


class RegistrationFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("asha", "asha@example.com", "pw-Str0ng!pass", first_name="Asha")
        self.other = User.objects.create_user("ravi", "ravi@example.com", "pw-Str0ng!pass")
        self.event = make_event(capacity=2)
        self.client.force_login(self.user)

    def post_register(self, event=None, **overrides):
        event = event or self.event
        return self.client.post(reverse("events:register", args=[event.pk]), {**PAYLOAD, **overrides})

    def test_successful_registration_updates_seats(self):
        response = self.post_register()
        reg = EventRegistration.objects.get(user=self.user, event=self.event)
        self.assertRedirects(response, reverse("events:confirmation", args=[reg.pk]))
        self.assertEqual(reg.status, "confirmed")
        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 1)

    def test_confirmation_page_content(self):
        self.post_register()
        reg = EventRegistration.objects.get()
        response = self.client.get(reverse("events:confirmation", args=[reg.pk]))
        self.assertContains(response, "You&#x27;re registered")
        self.assertContains(response, "Asha Patil")

    def test_duplicate_registration_prevented(self):
        self.post_register()
        self.post_register()
        self.assertEqual(EventRegistration.objects.filter(user=self.user, event=self.event).count(), 1)
        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 1)
        with self.assertRaises(RegistrationError) as ctx:
            register_for_event(self.user, self.event.pk, **PAYLOAD)
        self.assertEqual(ctx.exception.code, "duplicate")

    def test_capacity_restriction(self):
        register_for_event(self.other, self.event.pk, **PAYLOAD)
        third = User.objects.create_user("third", "t@example.com", "pw")
        register_for_event(third, self.event.pk, **PAYLOAD)
        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 0)
        response = self.post_register()
        self.assertEqual(response.status_code, 302)
        self.assertFalse(EventRegistration.objects.filter(user=self.user).exists())
        with self.assertRaises(RegistrationError) as ctx:
            register_for_event(self.user, self.event.pk, **PAYLOAD)
        self.assertEqual(ctx.exception.code, "full")

    def test_deadline_passed_blocks_registration(self):
        late = make_event("Late", deadline_hours_before=-1 * 24 * 11)  # deadline already passed
        late.registration_deadline = timezone.now() - timedelta(hours=1)
        late.save()
        self.post_register(event=late)
        self.assertFalse(EventRegistration.objects.filter(event=late).exists())
        with self.assertRaises(RegistrationError) as ctx:
            register_for_event(self.user, late.pk, **PAYLOAD)
        self.assertEqual(ctx.exception.code, "closed")

    def test_invalid_phone_and_name_rejected(self):
        response = self.post_register(phone="abc")
        self.assertContains(response, "valid phone number")
        response = self.post_register(full_name=" ")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(EventRegistration.objects.exists())

    def test_cancel_registration_frees_seat(self):
        self.post_register()
        reg = EventRegistration.objects.get()
        response = self.client.post(reverse("events:cancel", args=[reg.pk]))
        self.assertRedirects(response, reverse("events:my_registrations"))
        reg.refresh_from_db()
        self.assertEqual(reg.status, "cancelled")
        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 2)

    def test_reregister_after_cancel_reuses_row(self):
        reg = register_for_event(self.user, self.event.pk, **PAYLOAD)
        cancel_registration(self.user, reg.pk)
        again = register_for_event(self.user, self.event.pk, **PAYLOAD)
        self.assertEqual(reg.pk, again.pk)
        self.assertEqual(again.status, "confirmed")
        self.assertEqual(EventRegistration.objects.count(), 1)

    def test_cannot_cancel_or_view_another_users_registration(self):
        reg = register_for_event(self.other, self.event.pk, **PAYLOAD)
        self.assertEqual(self.client.post(reverse("events:cancel", args=[reg.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("events:confirmation", args=[reg.pk])).status_code, 404)
        reg.refresh_from_db()
        self.assertEqual(reg.status, "confirmed")

    def test_cancel_requires_post(self):
        reg = register_for_event(self.user, self.event.pk, **PAYLOAD)
        self.assertEqual(self.client.get(reverse("events:cancel", args=[reg.pk])).status_code, 405)

    def test_dashboard_counts(self):
        reg = register_for_event(self.user, self.event.pk, **PAYLOAD)
        other_event = make_event("Second", days=15)
        reg2 = register_for_event(self.user, other_event.pk, **PAYLOAD)
        cancel_registration(self.user, reg2.pk)
        past = make_event("Past one", days=-3, deadline_hours_before=48)
        EventRegistration.objects.create(user=self.user, event=past, **PAYLOAD)
        response = self.client.get(reverse("events:dashboard"))
        self.assertEqual(response.context["stats"], {"total": 3, "upcoming": 1, "completed": 1, "cancelled": 1})
        self.assertContains(response, self.event.title)

    def test_my_registrations_lists_only_own(self):
        register_for_event(self.user, self.event.pk, **PAYLOAD)
        other_event = make_event("Ravi Only", days=12)
        register_for_event(self.other, other_event.pk, **PAYLOAD)
        response = self.client.get(reverse("events:my_registrations"))
        self.assertContains(response, self.event.title)
        self.assertNotContains(response, "Ravi Only")


class ModelAndCommandTests(TestCase):
    def test_capacity_change_recalculates_seats(self):
        event = make_event(capacity=5)
        user = User.objects.create_user("u", "u@example.com", "pw")
        register_for_event(user, event.pk, **PAYLOAD)
        event.capacity = 10
        event.save()
        event.refresh_from_db()
        self.assertEqual(event.available_seats, 9)

    def test_admin_deleting_registration_restores_seat(self):
        event = make_event(capacity=3)
        user = User.objects.create_user("u", "u@example.com", "pw")
        reg = register_for_event(user, event.pk, **PAYLOAD)
        EventRegistration.objects.filter(pk=reg.pk).delete()
        event.refresh_from_db()
        self.assertEqual(event.available_seats, 3)

    def test_seed_command_is_idempotent(self):
        call_command("seed_events", verbosity=0)
        first = Event.objects.count()
        self.assertGreaterEqual(first, 6)
        call_command("seed_events", verbosity=0)
        self.assertEqual(Event.objects.count(), first)


class AdminAccessTests(TestCase):
    def test_non_staff_cannot_access_admin(self):
        user = User.objects.create_user("plain", "p@example.com", "pw")
        self.client.force_login(user)
        response = self.client.get("/admin/events/event/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])

    def test_staff_can_access_admin(self):
        admin = User.objects.create_superuser("boss", "b@example.com", "pw")
        self.client.force_login(admin)
        self.assertEqual(self.client.get("/admin/events/eventregistration/").status_code, 200)
