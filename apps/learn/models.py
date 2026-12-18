from django.conf import settings
from django.db import models


class Letter(models.Model):
    """A letter of the Uzbek fingerspelling (daktil) alphabet."""
    TYPE_CHOICES = [
        ('vowel', 'Unli'),
        ('consonant', 'Undosh'),
    ]

    letter = models.CharField(max_length=3, help_text="Masalan: A, O', Sh")
    order = models.PositiveSmallIntegerField(default=0)
    type = models.CharField(max_length=10, choices=TYPE_CHOICES, default='consonant')
    word = models.CharField(max_length=100, blank=True, help_text="Misol so'z")
    description = models.TextField(blank=True, help_text="Ishora qanday ko'rsatiladi")
    image = models.CharField(max_length=255, blank=True, help_text="static/ ichidagi yo'l")
    video = models.CharField(max_length=255, blank=True, help_text="static/ ichidagi yo'l")

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return self.letter


class Topic(models.Model):
    """A dictionary category (e.g. Ranglar, Raqamlar)."""
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=60, blank=True, db_index=True)
    emoji = models.CharField(max_length=16, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return self.name


class Word(models.Model):
    word = models.CharField(max_length=100)
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name='words')
    emoji = models.CharField(max_length=16, blank=True)
    syllables = models.CharField(max_length=150, blank=True, help_text="Masalan: sa-lom")
    image = models.CharField(max_length=255, blank=True, help_text="static/ ichidagi yo'l")
    video = models.CharField(max_length=255, blank=True, help_text="static/ ichidagi yo'l")
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['topic__order', 'order', 'id']

    def __str__(self):
        return self.word


class Unit(models.Model):
    """A section of the learning path (Bo'lim)."""
    title = models.CharField(max_length=120)
    description = models.CharField(max_length=255, blank=True)
    icon = models.CharField(max_length=16, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return self.title


class Lesson(models.Model):
    KIND_LETTERS = 'letters'
    KIND_CHECKPOINT = 'checkpoint'
    KIND_CHOICES = [
        (KIND_LETTERS, 'Harflar darsi'),
        (KIND_CHECKPOINT, 'Sinov'),
    ]

    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name='lessons')
    key = models.CharField(max_length=20, unique=True, help_text="Barqaror ID: '1', 'cp1' (veb progress bilan mos)")
    order = models.PositiveSmallIntegerField(default=0)
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default=KIND_LETTERS)
    title = models.CharField(max_length=120)
    description = models.CharField(max_length=255, blank=True)
    xp = models.PositiveSmallIntegerField(default=10)
    letters = models.CharField(
        max_length=200,
        help_text="Vergul bilan ajratilgan harflar: A,B yoki sinov uchun barcha qamrab olingan harflar",
    )
    question_count = models.PositiveSmallIntegerField(
        default=0, help_text="0 — har bir harf uchun 2 ta savol; sinovlarda odatda 15"
    )
    hearts = models.PositiveSmallIntegerField(default=0, help_text="0 — cheklovsiz; sinovlarda 3")

    class Meta:
        ordering = ['unit__order', 'order', 'id']

    def __str__(self):
        return f"{self.key}: {self.title}"

    @property
    def letter_list(self):
        return [part.strip() for part in self.letters.split(',') if part.strip()]


class LessonCompletion(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='lesson_completions')
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='completions')
    xp_earned = models.PositiveIntegerField(default=0)
    best_score = models.PositiveSmallIntegerField(default=0, help_text="Foizda, 0-100")
    attempts = models.PositiveIntegerField(default=1)
    completed_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'lesson')
        ordering = ['completed_at']

    def __str__(self):
        return f"{self.user} — {self.lesson.key}"
