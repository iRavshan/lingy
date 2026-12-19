"""
Text → sign sequence.

Words (and multi-word phrases) that have a sign video in the dictionary are
shown as that video; everything else is fingerspelled letter by letter, the
same way the website translator does it.
"""
import re

from apps.learn.models import Letter, Word

from .utils import normalize_uz

TOKEN_RE = re.compile(r"[a-zöğşç']+|\d+")


def split_letters(word):
    """One sign per letter; the tutuq belgisi (') has no sign."""
    return [char.upper() for char in word if char.isalpha()]


def translate(text):
    """Return a list of segments: {'type': 'word'|'letters', ...} (media paths, not URLs)."""
    words = [w for w in Word.objects.exclude(video='')]
    phrases = {}
    for w in words:
        phrases.setdefault(normalize_uz(w.word).lower(), w)
    max_len = max((len(k.split()) for k in phrases), default=1)

    letters = {l.letter: l for l in Letter.objects.all()}
    tokens = TOKEN_RE.findall(normalize_uz(text).lower())

    segments, i = [], 0
    while i < len(tokens):
        # Longest dictionary phrase starting at this token wins
        for size in range(min(max_len, len(tokens) - i), 0, -1):
            candidate = ' '.join(tokens[i:i + size])
            if candidate in phrases:
                word = phrases[candidate]
                segments.append({'type': 'word', 'text': word.word, 'word': word})
                i += size
                break
        else:
            token = tokens[i].strip("'")
            i += 1
            if not token or token.isdigit():
                continue
            spelled = [letters[k] for k in split_letters(token) if k in letters]
            if spelled:
                segments.append({'type': 'letters', 'text': token, 'letters': spelled})
    return segments
