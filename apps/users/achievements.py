"""Achievements: what a learner can earn, and how far along they are.

Each achievement counts one measure (lessons done, best streak, XP, passed tests or perfect
lessons) up to a goal. Nothing is stored: progress is worked out from the account each time.
"""
from django.templatetags.static import static

# key, title, description, measure, goal (None = every lesson / every test in the course)
ACHIEVEMENTS = [
    ('first_step', "Boşlanğiç qadam", "Birinçi darsni yakunlang", 'lessons', 1),
    ('curious', "Qiziquvçan", "5 ta darsni yakunlang", 'lessons', 5),
    ('tireless', "Tinimsiz", "10 ta darsni yakunlang", 'lessons', 10),
    ('graduate', "UzSL asoslari", "Kursdagi barça darslarni yakunlang", 'lessons', None),
    ('flame', "Alanga!", "3 kun ketma-ket şuğullaning", 'streak', 3),
    ('week', "Bir hafta", "7 kun ketma-ket şuğullaning", 'streak', 7),
    ('iron_will', "Temir iroda", "30 kun ketma-ket şuğullaning", 'streak', 30),
    ('star', "Yulduzça", "100 XP töplang", 'xp', 100),
    ('lightning', "Çaqmoq", "500 XP töplang", 'xp', 500),
    ('diamond', "Olmos", "1000 XP töplang", 'xp', 1000),
    ('first_test', "Birinçi sinov", "Bitta sinovdan öting", 'tests', 1),
    ('champion', "Imtihon ğolibi", "Barça sinovlardan öting", 'tests', None),
    ('perfect', "Benuqson", "Darsni 100% natija bilan yakunlang", 'perfect', 1),
]


def _measures(user, profile):
    from apps.learn.models import Lesson, LessonCompletion

    done = LessonCompletion.objects.filter(user=user)
    lessons = Lesson.objects.all()
    return {
        'lessons': done.count(),
        'lessons_total': lessons.count(),
        'streak': max(profile.longest_streak, profile.current_streak),
        'xp': profile.total_xp,
        'tests': done.filter(lesson__kind=Lesson.KIND_CHECKPOINT).count(),
        'tests_total': lessons.filter(kind=Lesson.KIND_CHECKPOINT).count(),
        'perfect': done.filter(best_score__gte=100).count(),
    }


def achievements_for(user, profile):
    """Every achievement with the learner's progress, in the order above."""
    m = _measures(user, profile)
    items = []
    for key, title, desc, measure, goal in ACHIEVEMENTS:
        goal = goal or m.get(f'{measure}_total') or 1
        value = min(m[measure], goal)
        items.append({
            'key': key,
            'title': title,
            'desc': desc,
            'value': value,
            'goal': goal,
            'percent': round(value * 100 / goal),
            'earned': value >= goal,
            'image': static(f'img/achievements/{key}.svg'),
        })
    return items


def closest(items, count=3):
    """The ones nearest to being earned; once all are earned, the last ones in the list."""
    open_ = [a for a in items if not a['earned']]
    if not open_:
        return items[-count:]
    order = {a['key']: i for i, a in enumerate(items)}
    open_.sort(key=lambda a: (-a['value'] / a['goal'], a['goal'] - a['value'], order[a['key']]))
    return open_[:count]
