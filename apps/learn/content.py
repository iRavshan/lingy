"""
Initial learning content (alphabet, dictionary, course).

This used to live as JavaScript arrays inside the templates. It is loaded into
the database by migration 0003 (and `manage.py seed_content`), so the website
and the mobile app share one source. Media paths are relative to `static/`
and are only stored when the file actually exists.
"""
from pathlib import Path

from django.conf import settings

from apps.api.utils import to_old_spelling

# letter, type, example word, how the sign is shown
ALPHABET = [
    ("A", "vowel", "Anor", "Kaft oçiq holda körsatiladi. Özbek alifbosining birinçi harfi."),
    ("B", "consonant", "Baliq", "Barmoqlar yiğilgan, boş barmoq yoniga qöyiladi."),
    ("D", "consonant", "Daraxt", "Körsatkiç barmoq yuqoriga, qolganlari yiğilgan."),
    ("E", "vowel", "Eşik", "Barmoqlar oçiq, kaft taşqariga qaragan holda."),
    ("F", "consonant", "Fil", "Boş va körsatkiç barmoqlar bir-biriga tegadi."),
    ("G", "consonant", "Gul", "Körsatkiç barmoq yon tomonga qaratiladi."),
    ("H", "consonant", "Huştak", "Kaft yon tomonga qaragan, barmoqlar yopiq."),
    ("I", "vowel", "Ilon", "Faqat körsatkiç barmoq yuqoriga kötariladi."),
    ("J", "consonant", "Jöja", "Körsatkiç va örta barmoqlar çalkaştiriladi."),
    ("K", "consonant", "Kitob", "Barmoqlar yuqoriga oçilgan, kaft oldinga."),
    ("L", "consonant", "Limon", "Boş, körsatkiç va jimjiloq barmoqlar oçiq."),
    ("M", "consonant", "Maktab", "Barmoqlar töliq yiğilgan muşt holati."),
    ("N", "consonant", "Non", "Boş barmoq körsatkiç va örta barmoqlar orasida."),
    ("O", "vowel", "Olov", "Boş va körsatkiç barmoqlar doira hosil qiladi."),
    ("P", "consonant", "Panda", "Körsatkiç barmoq pastga qaratilgan."),
    ("Q", "consonant", "Qulf", "Körsatkiç va jimjiloq barmoqlar kötarilgan."),
    ("R", "consonant", "Raketa", "Körsatkiç va örta barmoqlar V şaklida."),
    ("S", "consonant", "Soat", "Barmoqlar oçiq, örta va nomsiz orasida böşliq."),
    ("T", "consonant", "Toşbaqa", "Boş barmoq yuqoriga kötarilgan."),
    ("U", "vowel", "Uzum", "Qöl silkitiş harakati bilan ifodalanadi."),
    ("V", "consonant", "Velosiped", "Ikki barmoq V şaklida kötariladi."),
    ("X", "consonant", "Xöroz", "Muşt holati, boş barmoq öng tomonda."),
    ("Y", "consonant", "Yölbars", "Körsatkiç barmoq oldinga qaratilgan."),
    ("Z", "consonant", "Zebra", "Muşt holati, körsatkiç barmoq engaşgan."),
    ("Ö", "vowel", "Örgimçak", "Qöl pastga qaratilgan holda doira şakli."),
    ("Ğ", "consonant", "Ğişt", "Boş barmoq va jimjiloq oçiq, qolganlar yiğiq."),
    ("Ş", "consonant", "Şilliqqurt", "Ikkala kaft birlaştirilgan holda."),
    ("Ç", "consonant", "Çumoli", "Barmoq uçlari bir nuqtada yiğilgan."),
]

# slug, name, emoji, [(word, emoji, syllables)]
TOPICS = [
    ("tanishuv", "Tanişuv", "👋", [
        ("Salom", "👋", "sa-lom"), ("Xayr", "👋", "xayr"), ("Rahmat", "🙏", "rah-mat"),
        ("Iltimos", "🤲", "il-ti-mos"), ("Keçirasiz", "😔", "ke-çi-ra-siz"), ("Ha", "✅", "ha"),
        ("Yöq", "❌", "yöq"), ("Ismim", "🏷️", "is-mim"), ("Yoş", "🎂", "yoş"),
        ("Qayerdan", "📍", "qa-yer-dan"),
        ("Tanişganimdan xursandman", "🤝", "ta-niş-ga-nim-dan xur-sand-man"),
    ]),
    ("qarindoshlar", "Qarindoşlar", "👨‍👩‍👧‍👦", [
        ("Ona", "👩", "o-na"), ("Ota", "👨", "o-ta"), ("Aka", "👦", "a-ka"), ("Opa", "👧", "o-pa"),
        ("Bola", "👶", "bo-la"), ("Bobo", "👴", "bo-bo"), ("Buvi", "👵", "bu-vi"), ("Oila", "👨‍👩‍👧", "o-i-la"),
    ]),
    ("oziq-ovqat", "Oziq-ovqat", "🍎", [
        ("Olma", "🍎", "ol-ma"), ("Banan", "🍌", "ba-nan"), ("Çoy", "🍵", "çoy"),
        ("Palov", "🍚", "pa-lov"), ("Göşt", "🥩", "göşt"), ("Meva", "🍇", "me-va"), ("Sut", "🥛", "sut"),
    ]),
    ("sabzavotlar", "Sabzavotlar", "🥕", [
        ("Tarvuz", "🍉", "tar-vuz"), ("Qovun", "🍈", "qo-vun"), ("Nöxat", "🫛", "nö-xat"),
        ("Jöxori", "🌽", "jö-xo-ri"), ("Sarimsoq piyoz", "🧄", "sa-rim-soq pi-yoz"),
        ("Lavlagi", "🫜", "lav-la-gi"), ("Rediska", "🌱", "re-dis-ka"), ("Turp", "🌱", "turp"),
        ("Şolğom", "🌱", "şol-ğom"),
    ]),
    ("hayvonlar", "Hayvonlar", "🐶", [
        ("Muşuk", "🐱", "mu-şuk"), ("It", "🐕", "it"), ("Quş", "🐦", "quş"),
        ("Baliq", "🐟", "ba-liq"), ("Ot", "🐴", "ot"), ("Sigir", "🐄", "si-gir"),
    ]),
    ("ranglar", "Ranglar", "🎨", [
        ("Qizil", "🔴", "qi-zil"), ("Kök", "🔵", "kök"), ("Yaşil", "🟢", "ya-şil"),
        ("Oq", "⚪", "oq"), ("Qora", "⚫", "qo-ra"), ("Sariq", "🟡", "sa-riq"),
        ("Puşti", "🩷", "puş-ti"), ("Kulrang", "🩶", "kul-rang"), ("Binafşa", "🟣", "bi-naf-şa"),
    ]),
    ("raqamlar", "Raqamlar", "🔢", [
        ("Bir", "1️⃣", "bir"), ("Ikki", "2️⃣", "ik-ki"), ("Uç", "3️⃣", "uç"), ("Tört", "4️⃣", "tört"),
        ("Beş", "5️⃣", "beş"), ("Olti", "6️⃣", "ol-ti"), ("Yetti", "7️⃣", "yet-ti"),
        ("Sakkiz", "8️⃣", "sak-kiz"), ("Töqqiz", "9️⃣", "töq-qiz"), ("Ön", "🔟", "ön"),
        ("Yigirma", "", "yi-gir-ma"), ("Öttiz", "", "öt-tiz"), ("Qirq", "", "qirq"),
        ("Ellik", "", "el-lik"), ("Oltmiş", "", "olt-miş"), ("Yetmiş", "", "yet-miş"),
        ("Sakson", "", "sak-son"), ("Töqson", "", "töq-son"), ("Yuz", "💯", "yuz"),
    ]),
    ("his-tuygular", "His-tuyğular", "😊", [
        ("Xursand", "😊", "xur-sand"), ("Ğamgin", "😢", "ğam-gin"), ("Qörqinçli", "😨", "qör-qinç-li"),
        ("Hayron", "😲", "hay-ron"), ("Sevgi", "❤️", "sev-gi"), ("Çarçagan", "😩", "çar-ça-gan"),
    ]),
    ("kundalik-hayot", "Kundalik hayot", "🏠", [
        ("Uy", "🏠", "uy"), ("Maktab", "🏫", "mak-tab"), ("Iş", "💼", "iş"), ("Ovqat", "🍽️", "ov-qat"),
        ("Kitob", "📖", "ki-tob"), ("Telefon", "📱", "te-le-fon"), ("Maşina", "🚗", "ma-şi-na"),
        ("Dökon", "🏪", "dö-kon"),
    ]),
    ("tabiat", "Tabiat", "🌿", [
        ("Quyoş", "☀️", "qu-yoş"), ("Oy", "🌙", "oy"), ("Yomğir", "🌧️", "yom-ğir"),
        ("Gul", "🌸", "gul"), ("Daraxt", "🌳", "da-raxt"), ("Toğ", "⛰️", "toğ"),
    ]),
]

# The learning path. Keys match the website's localStorage ids ('1', 'cp1').
LETTERS_ORDER = [row[0] for row in ALPHABET]
UNITS = [
    {
        "title": "Bölim 1: Harflar",
        "description": "Daktil alifbosi harflarini töliq örganiş",
        "icon": "🅰️",
        "lessons": [
            ("1", "letters", "A, B harflari", "Daktil alifbosini boşlaş", 10, "A,B"),
            ("2", "letters", "D, E harflari", "Navbatdagi harflar", 15, "D,E"),
            ("3", "letters", "F, G harflari", "Daktil davomi", 15, "F,G"),
            ("4", "letters", "H, I harflari", "Daktil davomi", 15, "H,I"),
            ("5", "letters", "J, K harflari", "Daktil davomi", 15, "J,K"),
            ("cp1", "checkpoint", "Birinçi sinov", "A dan K gaça", 30, ",".join(LETTERS_ORDER[:10])),
            ("6", "letters", "L, M harflari", "Daktil davomi", 15, "L,M"),
            ("7", "letters", "N, O harflari", "Daktil davomi", 15, "N,O"),
            ("8", "letters", "P, Q harflari", "Daktil davomi", 15, "P,Q"),
            ("9", "letters", "R, S harflari", "Daktil davomi", 15, "R,S"),
            ("10", "letters", "T, U harflari", "Daktil davomi", 15, "T,U"),
            ("cp2", "checkpoint", "Ikkinçi sinov", "L dan U gaça", 30, ",".join(LETTERS_ORDER[:20])),
            ("11", "letters", "V, X harflari", "Daktil davomi", 15, "V,X"),
            ("12", "letters", "Y, Z harflari", "Daktil davomi", 15, "Y,Z"),
            ("13", "letters", "Ö, Ğ harflari", "Maxsus harflar", 20, "Ö,Ğ"),
            ("14", "letters", "Ş, Ç harflari", "Maxsus harflar", 20, "Ş,Ç"),
            ("cp3", "checkpoint", "Yakuniy imtihon", "Barça harflar böyiça", 100, ",".join(LETTERS_ORDER)),
        ],
    },
]


def _static_dir():
    return Path(settings.BASE_DIR) / 'static'


def _find(folder, stem, exts):
    """Return 'folder/<file>' for the first existing file matching stem (case-insensitive).

    Media files keep their names in the old spelling (sh.png, To'rt.mp4).
    """
    stem = to_old_spelling(stem)
    directory = _static_dir() / folder
    if not directory.is_dir():
        return ''
    wanted = {f"{stem}{ext}".lower() for ext in exts}
    for item in directory.iterdir():
        if item.name.lower() in wanted:
            return f"{folder}/{item.name}"
    return ''


def seed(Letter, Topic, Word, Unit, Lesson):
    """Idempotent: creates or updates rows, never deletes admin-added content."""
    for order, (letter, kind, word, desc) in enumerate(ALPHABET, start=1):
        Letter.objects.update_or_create(
            letter=letter,
            defaults={
                'order': order, 'type': kind, 'word': word, 'description': desc,
                'image': _find('img/alphabet', letter.lower(), ['.png', '.webp']),
                'video': _find('img/pron', letter, ['.mp4']),
            },
        )

    for t_order, (slug, name, emoji, words) in enumerate(TOPICS, start=1):
        topic, _ = Topic.objects.update_or_create(
            slug=slug, defaults={'name': name, 'emoji': emoji, 'order': t_order},
        )
        for w_order, (text, w_emoji, syllables) in enumerate(words, start=1):
            Word.objects.update_or_create(
                topic=topic, word=text,
                defaults={
                    'emoji': w_emoji, 'syllables': syllables, 'order': w_order,
                    'image': _find('img/img_words', text.lower().replace(' ', '_'), ['.png', '.webp']),
                    'video': _find('img/pron_words', text, ['.mp4']),
                },
            )

    for u_order, unit_data in enumerate(UNITS, start=1):
        unit, _ = Unit.objects.update_or_create(
            title=unit_data['title'],
            defaults={'description': unit_data['description'], 'icon': unit_data['icon'], 'order': u_order},
        )
        for l_order, (key, kind, title, desc, xp, letters) in enumerate(unit_data['lessons'], start=1):
            is_cp = kind == 'checkpoint'
            Lesson.objects.update_or_create(
                key=key,
                defaults={
                    'unit': unit, 'order': l_order, 'kind': kind, 'title': title,
                    'description': desc, 'xp': xp, 'letters': letters,
                    'question_count': 15 if is_cp else 0,
                    'hearts': 3 if is_cp else 0,
                },
            )
