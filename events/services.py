"""Registration business logic, shared by the website and the REST API."""
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Event, EventRegistration


class RegistrationError(Exception):
    """A user-facing reason why a registration or cancellation was refused."""

    def __init__(self, message, code="invalid"):
        super().__init__(message)
        self.message = message
        self.code = code  # "not_found", "duplicate", "full", "closed", "invalid"


@transaction.atomic
def register_for_event(user, event_id, full_name, email, phone):
    # Lock the event row so two people can't take the last seat at the same time.
    try:
        event = Event.objects.select_for_update().get(pk=event_id)
    except Event.DoesNotExist:
        raise RegistrationError("This event does not exist.", "not_found")

    now = timezone.now()
    if event.starts_at <= now:
        raise RegistrationError("This event has already started or ended.", "closed")
    if event.registration_deadline <= now:
        raise RegistrationError("Registration for this event has closed.", "closed")

    existing = EventRegistration.objects.filter(user=user, event=event).first()
    if existing and existing.is_confirmed:
        raise RegistrationError("You are already registered for this event.", "duplicate")

    if event.confirmed_count >= event.capacity:
        raise RegistrationError("Sorry, this event is fully booked.", "full")

    try:
        with transaction.atomic():
            if existing:  # re-registering after a cancellation reuses the same row
                existing.full_name, existing.email, existing.phone = full_name, email, phone
                existing.status = EventRegistration.Status.CONFIRMED
                existing.save()
                return existing
            return EventRegistration.objects.create(
                user=user, event=event, full_name=full_name, email=email, phone=phone
            )
    except IntegrityError:
        raise RegistrationError("You are already registered for this event.", "duplicate")


@transaction.atomic
def cancel_registration(user, registration_id):
    # Filtering by user means nobody can cancel (or even discover) another user's registration.
    try:
        registration = (
            EventRegistration.objects.select_for_update()
            .select_related("event")
            .get(pk=registration_id, user=user)
        )
    except EventRegistration.DoesNotExist:
        raise RegistrationError("Registration not found.", "not_found")

    if not registration.is_confirmed:
        raise RegistrationError("This registration is already cancelled.", "invalid")
    if registration.event.is_past:
        raise RegistrationError("You can't cancel a registration for an event that has started.", "closed")

    registration.status = EventRegistration.Status.CANCELLED
    registration.save()
    return registration
