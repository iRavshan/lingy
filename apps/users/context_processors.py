from .models import UserProfile
from .streak import MAX_FREEZES, weekly_streak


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
