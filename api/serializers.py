from rest_framework import serializers

from events.models import Event, EventRegistration
from events.validators import clean_phone
from django.core.exceptions import ValidationError as DjangoValidationError


class EventSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    registration_open = serializers.BooleanField(read_only=True)
    image = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            "id", "title", "description", "date", "time", "venue", "category", "category_display",
            "image", "capacity", "available_seats", "registration_deadline",
            "registration_open", "created_at",
        ]

    def get_image(self, obj):
        return obj.image.url if obj.image else None


class RegistrationSerializer(serializers.ModelSerializer):
    event = EventSerializer(read_only=True)

    class Meta:
        model = EventRegistration
        fields = ["id", "event", "full_name", "email", "phone", "status", "created_at"]


class RegisterRequestSerializer(serializers.Serializer):
    event = serializers.IntegerField(min_value=1)
    full_name = serializers.CharField(min_length=2, max_length=150)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=20)

    def validate_full_name(self, value):
        return " ".join(value.split())

    def validate_phone(self, value):
        try:
            return clean_phone(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
