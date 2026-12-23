import json

from .models import UserProfile
from .streak import MAX_FREEZES, weekly_streak


def progress_context(request):
    """`learn_progress`: the account's lessons, XP and daily task as JSON for static/js/progress.js."""
    def learn_progress():  # runs only in templates that use it
        from apps.api.hearts import hearts_data
        from apps.api.progress import completed_keys, daily_progress

        user = request.user
        if not user.is_authenticated:
            return 'null'
        profile, _ = UserProfile.objects.get_or_create(user=user)
        daily = daily_progress(user, profile)
        return json.dumps({
            'user': user.pk,
            'total_xp': profile.total_xp,
            'completed': sorted(completed_keys(user)),
            'daily_done': daily['done'],
            'daily_target': daily['target'],
            'hearts': hearts_data(profile),
        })

    cache = {}

    def look():  # avatar and status badge for the sidebar's Profil item
        if 'look' not in cache:
            from .avatars import user_look

            user = request.user
            profile = UserProfile.objects.filter(user=user).first() if user.is_authenticated else None
            cache['look'] = user_look(user, profile)
        return cache['look']

    def guest_daily_target():  # a guest's daily task, from the answer at /user/start/
        from apps.api.progress import DAILY_TARGET, DEFAULT_DAILY_TARGET

        answers = request.session.get('onboarding') if hasattr(request, 'session') else None
        goal = answers.get('daily_goal') if isinstance(answers, dict) else None
        return DAILY_TARGET.get(goal, DEFAULT_DAILY_TARGET)

    return {'learn_progress': learn_progress, 'user_look': look, 'guest_daily_target': guest_daily_target}


def streak_context(request):
    """Adds streak data to all templates."""
    if not request.user.is_authenticated:
        return {}

    try:
        profile = request.user.profile
    except UserProfile.DoesNotExist:
        return {'streak_count': 0, 'streak_freezes_left': MAX_FREEZES, 'weekly_streak': []}

    return {
        'streak_count': profile.current_streak,
        'streak_freezes_left': MAX_FREEZES - profile.streak_freezes_used,
        'weekly_streak': weekly_streak(request.user),
    }
