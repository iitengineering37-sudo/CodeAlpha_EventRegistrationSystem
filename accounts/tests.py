from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()

VALID = {
    "username": "asha", "first_name": "Asha Patil", "email": "asha@example.com",
    "password1": "Str0ng-Pass!word", "password2": "Str0ng-Pass!word",
}


class AuthTests(TestCase):
    def test_signup_creates_user_with_hashed_password_and_logs_in(self):
        response = self.client.post(reverse("accounts:register"), VALID)
        self.assertRedirects(response, reverse("events:dashboard"))
        user = User.objects.get(username="asha")
        self.assertNotEqual(user.password, VALID["password1"])
        self.assertTrue(user.password.startswith(("pbkdf2_", "argon2", "bcrypt", "scrypt")))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_signup_rejects_weak_password(self):
        data = {**VALID, "password1": "12345678", "password2": "12345678"}
        response = self.client.post(reverse("accounts:register"), data)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="asha").exists())

    def test_signup_rejects_duplicate_email(self):
        User.objects.create_user("other", "asha@example.com", "x")
        response = self.client.post(reverse("accounts:register"), VALID)
        self.assertContains(response, "already exists")

    def test_login_and_logout(self):
        User.objects.create_user("ravi", "ravi@example.com", "Str0ng-Pass!word")
        response = self.client.post(reverse("accounts:login"), {"username": "ravi", "password": "Str0ng-Pass!word"})
        self.assertRedirects(response, reverse("events:dashboard"))
        self.client.post(reverse("accounts:logout"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_wrong_password(self):
        User.objects.create_user("ravi", "ravi@example.com", "Str0ng-Pass!word")
        response = self.client.post(reverse("accounts:login"), {"username": "ravi", "password": "nope"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_requires_post(self):
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("events:dashboard"))
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={reverse('events:dashboard')}")
