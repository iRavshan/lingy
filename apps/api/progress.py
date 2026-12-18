"""Learning-path rules: lesson order, locking, XP and question generation."""
import random

from django.utils import timezone

from apps.learn.models import Lesson, LessonCompletion, Letter

# Lessons per day for each daily goal chosen at onboarding
DAILY_TARGET = {'casual': 1, 'regular': 3, 'serious': 5}
DEFAULT_DAILY_TARGET = 3
OPTIONS_PER_QUESTION = 4


def ordered_lessons():
    return list(Lesson.objects.select_related('unit').order_by('unit__order', 'order', 'id'))


def completed_keys(user):
    if not user or not user.is_authenticated:
        return set()
    return set(LessonCompletion.objects.filter(user=user).values_list('lesson__key', flat=True))


def lesson_statuses(lessons, done):
    """completed / current / locked — the first not-completed lesson is 'current'."""
    statuses, current_found = {}, False
    for lesson in lessons:
        if lesson.key in done:
            statuses[lesson.key] = 'completed'
        elif not current_found:
            statuses[lesson.key] = 'current'
            current_found = True
        else:
            statuses[lesson.key] = 'locked'
    return statuses


def compute_xp(lesson, mistakes):
    """Return (passed, xp). Checkpoints have hearts; fewer hearts left → less XP (rounded down to 5)."""
    if not lesson.hearts:
        return True, lesson.xp
    left = lesson.hearts - mistakes
    if left <= 0:
        return False, 0
    if left >= lesson.hearts:
        return True, lesson.xp
    xp = lesson.xp * left / lesson.hearts
    return True, max(5, int(xp // 5) * 5)


def daily_progress(user, profile):
    today = timezone.localdate()
    done_today = LessonCompletion.objects.filter(user=user, updated_at__date=today).count()
    target = DAILY_TARGET.get(profile.daily_goal, DEFAULT_DAILY_TARGET)
    return {'target': target, 'done': done_today, 'completed': done_today >= target}


def build_questions(lesson):
    """Random multiple-choice questions, same rules as the website lessons."""
    letters = {l.letter: l for l in Letter.objects.filter(letter__in=lesson.letter_list)}
    targets = [letters[k] for k in lesson.letter_list if k in letters]
    if not targets:
        return []

    if lesson.kind == Lesson.KIND_CHECKPOINT:
        option_pool = [l.letter for l in targets]
    else:
        option_pool = list(Letter.objects.values_list('letter', flat=True))

    def options_for(answer):
        others = [o for o in option_pool if o != answer]
        picked = random.sample(others, min(OPTIONS_PER_QUESTION - 1, len(others)))
        opts = picked + [answer]
        random.shuffle(opts)
        return opts

    pool = []
    for letter in targets:
        if letter.image:
            pool.append(('image', letter, "Ushbu imo-ishora qaysi harfni bildiradi?"))
        if letter.video:
            pool.append(('video', letter, "Ushbu ishora qaysi harf?"))
    random.shuffle(pool)
    if lesson.question_count:
        pool = pool[:lesson.question_count]

    return [
        {
            'type': kind,
            'prompt': prompt,
            'media': letter.image if kind == 'image' else letter.video,
            'answer': letter.letter,
            'options': options_for(letter.letter),
        }
        for kind, letter, prompt in pool
    ]
