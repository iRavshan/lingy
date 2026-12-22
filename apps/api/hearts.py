"""
Hearts: one pool for every lesson. A wrong answer costs a heart; with none left no
lesson can be finished until one comes back. They come back one by one over time.
"""
from datetime import timedelta

from django.utils import timezone

MAX_HEARTS = 5
REFILL_EVERY = timedelta(minutes=30)


def refill(profile, now=None):
    """Add the hearts that have come back since the last change (in memory, not saved)."""
    now = now or timezone.now()
    if profile.hearts >= MAX_HEARTS:
        profile.hearts, profile.hearts_updated_at = MAX_HEARTS, None
        return
    if profile.hearts_updated_at is None:
        profile.hearts_updated_at = now
        return
    gained = int((now - profile.hearts_updated_at) / REFILL_EVERY)
    if gained:
        profile.hearts = min(MAX_HEARTS, profile.hearts + gained)
        profile.hearts_updated_at = (
            None if profile.hearts >= MAX_HEARTS else profile.hearts_updated_at + gained * REFILL_EVERY
        )


def hearts_data(profile, now=None):
    """{'count', 'max', 'next_in'}: next_in is seconds until the next heart (None when full)."""
    now = now or timezone.now()
    refill(profile, now)
    next_in = None
    if profile.hearts_updated_at is not None:
        next_in = max(0, int((profile.hearts_updated_at + REFILL_EVERY - now).total_seconds()))
    return {'count': profile.hearts, 'max': MAX_HEARTS, 'next_in': next_in}


def lose_heart(profile):
    """Take one heart. `profile` must be locked for update."""
    now = timezone.now()
    refill(profile, now)
    if profile.hearts > 0:
        if profile.hearts >= MAX_HEARTS:
            profile.hearts_updated_at = now  # refilling starts with the first lost heart
        profile.hearts -= 1
    profile.save(update_fields=['hearts', 'hearts_updated_at'])
    return hearts_data(profile, now)
