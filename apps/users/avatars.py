"""Avatar pictures people choose in settings (static/img/avatars/<key>.svg)."""
from django.templatetags.static import static

AVATARS = ['aziz', 'malika', 'nodira', 'timur', 'laylo', 'bobur', 'zilola', 'bobo']


def avatar_key(user, profile=None):
    """The chosen avatar, or a fixed one per account until something is chosen."""
    key = getattr(profile, 'avatar', '') if profile is not None else ''
    if key in AVATARS:
        return key
    return AVATARS[(user.pk or 0) % len(AVATARS)] if user.is_authenticated else AVATARS[0]


def avatar_url(key):
    return static(f'img/avatars/{key}.svg')
