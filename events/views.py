from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import RegistrationForm
from .models import Event, EventRegistration
from .services import RegistrationError, cancel_registration, register_for_event


def home(request):
    featured = list(Event.objects.upcoming()[:3])
    counts = dict(
        Event.objects.upcoming().values_list("category").annotate(n=Count("id")).order_by()
    )
    categories = [(value, label, counts.get(value, 0)) for value, label in Event.Category.choices]
    return render(
        request,
        "home.html",
        {"featured": featured, "next_event": featured[0] if featured else None, "categories": categories},
    )


def event_list(request):
    events = Event.objects.upcoming()
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    if query:
        events = events.filter(Q(title__icontains=query) | Q(venue__icontains=query))
    if category in Event.Category.values:
        events = events.filter(category=category)
    else:
        category = ""
    return render(
        request,
        "events/list.html",
        {"events": events, "query": query, "category": category, "categories": Event.Category.choices},
    )


def event_detail(request, pk):
    event = get_object_or_404(Event, pk=pk)
    registration = None
    if request.user.is_authenticated:
        registration = EventRegistration.objects.filter(user=request.user, event=event).first()
    return render(request, "events/detail.html", {"event": event, "registration": registration})


@login_required
def register(request, pk):
    event = get_object_or_404(Event, pk=pk)
    existing = EventRegistration.objects.filter(user=request.user, event=event).first()
    if existing and existing.is_confirmed:
        messages.info(request, "You are already registered for this event.")
        return redirect("events:confirmation", pk=existing.pk)

    if not event.registration_open:
        messages.error(request, f"Registration isn't available for this event: {event.availability_label.lower()}.")
        return redirect("events:detail", pk=event.pk)

    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            try:
                registration = register_for_event(request.user, event.pk, **form.cleaned_data)
            except RegistrationError as exc:
                messages.error(request, exc.message)
                return redirect("events:detail", pk=event.pk)
            messages.success(request, "You're registered! See you there.")
            return redirect("events:confirmation", pk=registration.pk)
    else:
        form = RegistrationForm(
            initial={"full_name": request.user.get_full_name(), "email": request.user.email}
        )
    return render(request, "events/register.html", {"event": event, "form": form})


@login_required
def confirmation(request, pk):
    # Scoped to the logged-in user: other people's registrations return 404.
    registration = get_object_or_404(
        EventRegistration.objects.select_related("event"), pk=pk, user=request.user
    )
    return render(request, "events/confirmation.html", {"registration": registration})


@login_required
def my_registrations(request):
    registrations = request.user.event_registrations.select_related("event")
    return render(request, "events/my_registrations.html", {"registrations": registrations})


@login_required
@require_POST
def cancel(request, pk):
    try:
        cancel_registration(request.user, pk)
        messages.success(request, "Your registration has been cancelled.")
    except RegistrationError as exc:
        if exc.code == "not_found":
            raise Http404
        messages.error(request, exc.message)
    return redirect(request.POST.get("next") or "events:my_registrations")


@login_required
def dashboard(request):
    registrations = list(request.user.event_registrations.select_related("event"))
    now = timezone.now()
    confirmed = [r for r in registrations if r.is_confirmed]
    upcoming = sorted((r for r in confirmed if r.event.starts_at > now), key=lambda r: r.event.starts_at)
    stats = {
        "total": len(registrations),
        "upcoming": len(upcoming),
        "completed": len([r for r in confirmed if r.event.starts_at <= now]),
        "cancelled": len([r for r in registrations if not r.is_confirmed]),
    }
    return render(request, "events/dashboard.html", {"stats": stats, "upcoming": upcoming[:5]})


def custom_404(request, exception=None):
    return render(request, "404.html", status=404)
