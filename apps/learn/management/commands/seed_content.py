from django.core.management.base import BaseCommand

from apps.learn.content import seed
from apps.learn.models import Lesson, Letter, Topic, Unit, Word


class Command(BaseCommand):
    help = "Alifbo, lug'at va kurs kontentini bazaga yuklaydi (qayta ishga tushirish xavfsiz)."

    def handle(self, *args, **options):
        seed(Letter, Topic, Word, Unit, Lesson)
        self.stdout.write(self.style.SUCCESS(
            f"Tayyor: {Letter.objects.count()} harf, {Topic.objects.count()} mavzu, "
            f"{Word.objects.count()} so'z, {Lesson.objects.count()} dars."
        ))
