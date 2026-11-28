from datetime import datetime, time, timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from events.models import Event

C = Event.Category

# (title, category, days from today, start time, venue, capacity, deadline days before event, description)
SAMPLES = [
    ("AI and Machine Learning Workshop", C.WORKSHOP, 12, time(10, 0), "Seminar Hall A, IICT, JNEC", 60, 2,
     "A hands-on introduction to machine learning. You will build and evaluate your first classification model with Python and scikit-learn, and learn how to read results without fooling yourself. Bring a laptop with Python 3 installed."),
    ("Web Development Bootcamp", C.BOOTCAMP, 20, time(9, 30), "Computer Lab 3, MGM University", 40, 3,
     "Two focused days covering HTML, CSS, JavaScript and a first Django app. Mentors sit with small groups so nobody gets stuck. You leave with a deployed portfolio page."),
    ("Python Programming Workshop", C.WORKSHOP, 7, time(14, 0), "Computer Lab 1, IICT", 50, 1,
     "Start from zero or sharpen the basics: data types, functions, files and simple projects. Exercises are graded live so you always know where you stand."),
    ("Technology Innovation Summit", C.SUMMIT, 35, time(9, 0), "MGM Auditorium, Chhatrapati Sambhajinagar", 300, 5,
     "Industry speakers, student demos and panel discussions on AI, IoT and the startup scene in Marathwada. Includes a networking lunch."),
    ("Cybersecurity Awareness Seminar", C.SEMINAR, 16, time(11, 0), "Seminar Hall B, JNEC", 120, 2,
     "Learn how phishing, weak passwords and fake apps actually work, and the simple habits that stop most attacks. Ends with a live demo and Q&A."),
    ("College Coding Competition", C.COMPETITION, 28, time(10, 0), "Main Computer Centre, MGM University", 80, 4,
     "A 3-hour individual contest with problems from easy to hard. Top three receive certificates and prizes; every participant gets a participation certificate."),
    ("Annual Tech Fest Cultural Night", C.CULTURAL, 42, time(18, 0), "Open Air Theatre, MGM Campus", 200, 3,
     "Music, dance and a student showcase to close the tech fest. Entry is free for registered participants."),
]


class Command(BaseCommand):
    help = "Create sample events. Safe to run repeatedly: existing titles are skipped."

    def handle(self, *args, **options):
        created = 0
        today = timezone.localdate()
        for title, category, days, start, venue, capacity, deadline_days, description in SAMPLES:
            if Event.objects.filter(title=title).exists():
                continue
            event_date = today + timedelta(days=days)
            starts = timezone.make_aware(datetime.combine(event_date, start))
            Event.objects.create(
                title=title, description=description, category=category, date=event_date,
                time=start, venue=venue, capacity=capacity,
                registration_deadline=starts - timedelta(days=deadline_days),
            )
            created += 1
        skipped = len(SAMPLES) - created
        self.stdout.write(self.style.SUCCESS(f"Created {created} event(s); skipped {skipped} that already exist."))
