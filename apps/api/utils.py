import re
import unicodedata

from django.templatetags.static import static

# Apostrophe variants used in Uzbek Latin text (o‘, g‘, oʻ, ...) → plain "'"
_APOSTROPHES = re.compile(r"[ʻʼ‘’`´]")


_OLD = {'ö': "o'", 'Ö': "O'", 'ğ': "g'", 'Ğ': "G'", 'ş': 'sh', 'Ş': 'Sh', 'ç': 'ch', 'Ç': 'Ch'}
_NEW = {"o'": 'ö', "g'": 'ğ', 'sh': 'ş', 'ch': 'ç'}
_OLD_LETTERS = re.compile(r"[og]'|sh|ch", re.IGNORECASE)


def normalize_uz(text):
    """Any spelling → the 2026 alphabet: o', g', sh, ch become ö, ğ, ş, ç."""
    def new_letter(match):
        pair = match.group()
        letter = _NEW[pair.lower()]
        return letter.upper() if pair[0].isupper() else letter

    text = _APOSTROPHES.sub("'", unicodedata.normalize('NFC', text or ''))
    return _OLD_LETTERS.sub(new_letter, text)


def to_old_spelling(text):
    """The reverse; used only to find media files, which keep their old names."""
    return ''.join(_OLD.get(char, char) for char in text)


def media_url(request, path):
    """Absolute URL for a file stored under static/, or None."""
    if not path:
        return None
    url = static(path)
    return request.build_absolute_uri(url) if request is not None else url
