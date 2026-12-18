import re

from django.templatetags.static import static

# Apostrophe variants used in Uzbek Latin text (o‘, g‘, oʻ, ...) → plain "'"
_APOSTROPHES = re.compile(r"[ʻʼ‘’`´]")


def normalize_uz(text):
    return _APOSTROPHES.sub("'", text or '')


def media_url(request, path):
    """Absolute URL for a file stored under static/, or None."""
    if not path:
        return None
    url = static(path)
    return request.build_absolute_uri(url) if request is not None else url
