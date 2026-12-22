"""Learning-path rules: lesson order, locking, XP and question generation."""
import random
from datetime import timedelta

from django.utils import timezone

from apps.learn.models import Lesson, LessonCompletion, Letter

# Lessons per day for each daily goal chosen at onboarding
DAILY_TARGET = {'casual': 1, 'regular': 3, 'serious': 5}
DEFAULT_DAILY_TARGET = 3
DAILY_BONUS_XP = 20  # once a day, when the target is reached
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
    """
    Return (passed, xp). A lesson is failed only by running out of the shared hearts,
    and then it is never sent. In checkpoints every mistake lowers the XP: `hearts`
    is the scale (3 → full, 2/3, 1/3), rounded down to 5.
    """
    if not lesson.hearts:
        return True, lesson.xp
    left = max(1, lesson.hearts - mistakes)
    if left >= lesson.hearts:
        return True, lesson.xp
    xp = lesson.xp * left / lesson.hearts
    return True, max(5, int(xp // 5) * 5)


def daily_progress(user, profile):
    today = timezone.localdate()
    done_today = LessonCompletion.objects.filter(user=user, updated_at__date=today).count()
    target = DAILY_TARGET.get(profile.daily_goal, DEFAULT_DAILY_TARGET)
    return {'target': target, 'done': done_today, 'completed': done_today >= target}


def award_daily_bonus(user, profile):
    """Give the daily-task XP if it has just been earned. `profile` must be locked for update."""
    today = timezone.localdate()
    if profile.daily_bonus_date == today or not daily_progress(user, profile)['completed']:
        return 0
    profile.daily_bonus_date = today
    profile.total_xp += DAILY_BONUS_XP
    profile.save(update_fields=['daily_bonus_date', 'total_xp'])
    return DAILY_BONUS_XP


def import_progress(user, profile, keys, today_keys, client_xp):
    """
    Move the progress a guest collected in the browser to the account.

    Lessons the account already has are skipped, so XP is never counted twice. XP comes
    from the lessons themselves, but not more than the browser had (exams passed with
    mistakes give less). `profile` must be locked for update.
    """
    had_progress = LessonCompletion.objects.filter(user=user).exists()
    xp_left, gained, created_any = client_xp, 0, False
    yesterday = timezone.now() - timedelta(days=1)
    for lesson in ordered_lessons():
        if lesson.key not in keys:
            continue
        xp = min(lesson.xp, xp_left)
        completion, created = LessonCompletion.objects.get_or_create(
            user=user, lesson=lesson, defaults={'xp_earned': xp},
        )
        if created:
            created_any = True
            xp_left -= xp
            gained += xp
            if lesson.key not in today_keys:
                # The real date is unknown; it must not count for today's task
                LessonCompletion.objects.filter(pk=completion.pk).update(completed_at=yesterday, updated_at=yesterday)
        elif lesson.key in today_keys:
            completion.save(update_fields=['updated_at'])
    if created_any and not had_progress and '15' in keys:
        # The former "Ng" lesson no longer exists, its XP stays
        gained += min(10, xp_left)
    if gained:
        profile.total_xp += gained
        profile.save(update_fields=['total_xp'])
    award_daily_bonus(user, profile)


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
            pool.append(('image', letter, "Uşbu imo-işora qaysi harfni bildiradi?"))
        if letter.video:
            pool.append(('video', letter, "Uşbu işora qaysi harf?"))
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
