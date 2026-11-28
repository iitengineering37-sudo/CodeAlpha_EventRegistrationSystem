from django.contrib import admin

from .models import Event, EventRegistration


class RegistrationInline(admin.TabularInline):
    model = EventRegistration
    extra = 0
    fields = ("full_name", "email", "phone", "status", "created_at")
    readonly_fields = ("created_at",)
    show_change_link = True


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "date", "time", "venue", "capacity", "available_seats", "registration_deadline")
    list_filter = ("category", "date")
    search_fields = ("title", "venue", "description")
    readonly_fields = ("available_seats", "created_at", "updated_at")
    date_hierarchy = "date"
    inlines = [RegistrationInline]


@admin.register(EventRegistration)
class EventRegistrationAdmin(admin.ModelAdmin):
    list_display = ("full_name", "email", "phone", "event", "status", "created_at")
    list_filter = ("event", "status")
    search_fields = ("full_name", "email", "phone", "user__username", "event__title")
    list_select_related = ("event", "user")
    readonly_fields = ("created_at", "updated_at")
    actions = ["mark_cancelled"]

    @admin.action(description="Cancel selected registrations")
    def mark_cancelled(self, request, queryset):
        for reg in queryset.filter(status=EventRegistration.Status.CONFIRMED):
            reg.status = EventRegistration.Status.CANCELLED
            reg.save()
