from datetime import datetime

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.urls import reverse
from django.utils import timezone

from .validators import validate_phone


class EventQuerySet(models.QuerySet):
    def upcoming(self):
        now = timezone.localtime()
        return self.filter(
            models.Q(date__gt=now.date()) | models.Q(date=now.date(), time__gte=now.time())
        )


class Event(models.Model):
    class Category(models.TextChoices):
        WORKSHOP = "workshop", "Workshop"
        BOOTCAMP = "bootcamp", "Bootcamp"
        SEMINAR = "seminar", "Seminar"
        SUMMIT = "summit", "Summit"
        COMPETITION = "competition", "Competition"
        CULTURAL = "cultural", "Cultural"

    title = models.CharField(max_length=200)
    description = models.TextField()
    date = models.DateField()
    time = models.TimeField()
    venue = models.CharField(max_length=255)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.WORKSHOP)
    image = models.ImageField(upload_to="events/", blank=True, null=True)
    capacity = models.PositiveIntegerField(
        "maximum participants", validators=[MinValueValidator(1)]
    )
    available_seats = models.PositiveIntegerField(editable=False, default=0)
    registration_deadline = models.DateTimeField()
    created_at = models.DateTimeField("event creation date", auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = EventQuerySet.as_manager()

    class Meta:
        ordering = ["date", "time"]
        indexes = [
            models.Index(fields=["date", "time"]),
            models.Index(fields=["category"]),
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("events:detail", args=[self.pk])

    # ---- derived state -------------------------------------------------
    @property
    def starts_at(self):
        return timezone.make_aware(datetime.combine(self.date, self.time))

    @property
    def is_past(self):
        return self.starts_at <= timezone.now()

    @property
    def deadline_passed(self):
        return self.registration_deadline <= timezone.now()

    @property
    def is_full(self):
        return self.available_seats <= 0

    @property
    def registration_open(self):
        return not self.is_past and not self.deadline_passed and not self.is_full

    @property
    def availability_label(self):
        if self.is_past:
            return "Event ended"
        if self.deadline_passed:
            return "Registration closed"
        if self.is_full:
            return "Fully booked"
        return f"{self.available_seats} of {self.capacity} seats left"

    @property
    def confirmed_count(self):
        return self.registrations.filter(status=EventRegistration.Status.CONFIRMED).count()

    # ---- validation & seat bookkeeping --------------------------------
    def clean(self):
        if self.capacity and self.pk and self.capacity < self.confirmed_count:
            raise ValidationError(
                {"capacity": f"Capacity cannot be lower than the {self.confirmed_count} confirmed registrations."}
            )
        if self.registration_deadline and self.date and self.time:
            if self.registration_deadline > self.starts_at:
                raise ValidationError(
                    {"registration_deadline": "The registration deadline must be before the event starts."}
                )

    def save(self, *args, **kwargs):
        # available_seats is always derived: capacity minus confirmed registrations.
        if self.pk:
            self.available_seats = max(self.capacity - self.confirmed_count, 0)
        else:
            self.available_seats = self.capacity
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"available_seats"}
        super().save(*args, **kwargs)

    def recalculate_seats(self):
        seats = max(self.capacity - self.confirmed_count, 0)
        Event.objects.filter(pk=self.pk).update(available_seats=seats)
        self.available_seats = seats


class EventRegistration(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="event_registrations"
    )
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="registrations")
    full_name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=20, validators=[validate_phone])
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.CONFIRMED)
    created_at = models.DateTimeField("registration date", auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "event"], name="unique_user_event_registration")
        ]
        indexes = [models.Index(fields=["user", "status"]), models.Index(fields=["event", "status"])]

    def __str__(self):
        return f"{self.full_name} → {self.event.title} ({self.status})"

    @property
    def is_confirmed(self):
        return self.status == self.Status.CONFIRMED

    @property
    def can_cancel(self):
        return self.is_confirmed and not self.event.is_past


@receiver([post_save, post_delete], sender=EventRegistration)
def keep_seats_in_sync(sender, instance, **kwargs):
    """Runs for every change (site, API, or admin) so available_seats never drifts."""
    instance.event.recalculate_seats()
