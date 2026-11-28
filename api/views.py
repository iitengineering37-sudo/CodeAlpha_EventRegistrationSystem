from django.db import DatabaseError, connection
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from events.models import Event
from events.services import RegistrationError, cancel_registration, register_for_event

from .serializers import EventSerializer, RegisterRequestSerializer, RegistrationSerializer

ERROR_STATUS = {
    "not_found": status.HTTP_404_NOT_FOUND,
    "duplicate": status.HTTP_409_CONFLICT,
    "full": status.HTTP_409_CONFLICT,
    "closed": status.HTTP_400_BAD_REQUEST,
    "invalid": status.HTTP_400_BAD_REQUEST,
}


def error_response(exc):
    return Response({"error": exc.message, "code": exc.code}, status=ERROR_STATUS.get(exc.code, 400))


class EventListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = EventSerializer
    queryset = Event.objects.all()
    pagination_class = None


class EventDetailView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = EventSerializer
    queryset = Event.objects.all()


class RegisterView(APIView):
    def post(self, request):
        serializer = RegisterRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            registration = register_for_event(
                request.user, data["event"], data["full_name"], data["email"], data["phone"]
            )
        except RegistrationError as exc:
            return error_response(exc)
        return Response(RegistrationSerializer(registration).data, status=status.HTTP_201_CREATED)


class MyRegistrationsView(generics.ListAPIView):
    serializer_class = RegistrationSerializer
    pagination_class = None

    def get_queryset(self):
        return self.request.user.event_registrations.select_related("event")


class CancelView(APIView):
    def post(self, request, pk):
        try:
            registration = cancel_registration(request.user, pk)
        except RegistrationError as exc:
            return error_response(exc)
        return Response(RegistrationSerializer(registration).data, status=status.HTTP_200_OK)


class HealthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        try:
            connection.ensure_connection()
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except DatabaseError:
            return Response({"status": "error", "database": "unavailable"}, status=503)
        return Response({"status": "ok", "database": "ok"})
