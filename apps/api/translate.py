"""
Text → sign sequence.

Words (and multi-word phrases) that have a sign video in the dictionary are
shown as that video; everything else is fingerspelled letter by letter, the
same way the website translator does it.
"""
import re

from apps.learn.models import Letter, Word

from .utils import normalize_uz

DIGRAPHS = ("o'", "g'", "sh", "ch", "ng")
TOKEN_RE = re.compile(r"[a-z']+|\d+")


def _letter_key(chunk):
    # "o'" → "O'", "sh" → "Sh", "a" → "A"
    return chunk[0].upper() + chunk[1:]


def split_letters(word):
    letters, i = [], 0
    while i < len(word):
        pair = word[i:i + 2]
        if pair in DIGRAPHS:
            letters.append(_letter_key(pair))
            i += 2
            continue
        ch = word[i]
        if ch.isalpha():
            letters.append(ch.upper())
        i += 1
    return letters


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
