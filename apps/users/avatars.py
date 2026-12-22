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


# Status badges shown on the avatar's top-right corner (static/img/status/<key>.svg); none by default
STATUSES = [
    ('study', "Örganyapman"),
    ('focus', "Diqqatim jamlangan"),
    ('rocket', "Oldinga!"),
    ('love', "Imo-işorani sevaman"),
    ('coffee', "Qahva tanaffusi"),
    ('party', "Bayram kayfiyati"),
    ('vacation', "Dam olyapman"),
    ('sleep', "Uyquda"),
]
STATUS_LABELS = dict(STATUSES)


def status_url(key):
    return static(f'img/status/{key}.svg') if key in STATUS_LABELS else ''


def user_look(user, profile):
    """What templates need to draw someone's avatar with its status badge."""
    status = getattr(profile, 'status', '') if profile is not None else ''
    return {
        'avatar': avatar_url(avatar_key(user, profile)),
        'status': status_url(status),
        'status_label': STATUS_LABELS.get(status, ''),
    }
