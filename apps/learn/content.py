"""
Initial learning content (alphabet, dictionary, course).

This used to live as JavaScript arrays inside the templates. It is loaded into
the database by migration 0003 (and `manage.py seed_content`), so the website
and the mobile app share one source. Media paths are relative to `static/`
and are only stored when the file actually exists.
"""
from pathlib import Path

from django.conf import settings

# letter, type, example word, how the sign is shown
ALPHABET = [
    ("A", "vowel", "Anor", "Kaft ochiq holda ko'rsatiladi. O'zbek alifbosining birinchi harfi."),
    ("B", "consonant", "Baliq", "Barmoqlar yig'ilgan, bosh barmoq yoniga qo'yiladi."),
    ("D", "consonant", "Daraxt", "Ko'rsatkich barmoq yuqoriga, qolganlari yig'ilgan."),
    ("E", "vowel", "Eshik", "Barmoqlar ochiq, kaft tashqariga qaragan holda."),
    ("F", "consonant", "Fil", "Bosh va ko'rsatkich barmoqlar bir-biriga tegadi."),
    ("G", "consonant", "Gul", "Ko'rsatkich barmoq yon tomonga qaratiladi."),
    ("H", "consonant", "Hushtak", "Kaft yon tomonga qaragan, barmoqlar yopiq."),
    ("I", "vowel", "Ilon", "Faqat ko'rsatkich barmoq yuqoriga ko'tariladi."),
    ("J", "consonant", "Jo'ja", "Ko'rsatkich va o'rta barmoqlar chalkashtiriladi."),
    ("K", "consonant", "Kitob", "Barmoqlar yuqoriga ochilgan, kaft oldinga."),
    ("L", "consonant", "Limon", "Bosh, ko'rsatkich va jimjiloq barmoqlar ochiq."),
    ("M", "consonant", "Maktab", "Barmoqlar to'liq yig'ilgan musht holati."),
    ("N", "consonant", "Non", "Bosh barmoq ko'rsatkich va o'rta barmoqlar orasida."),
    ("O", "vowel", "Olov", "Bosh va ko'rsatkich barmoqlar doira hosil qiladi."),
    ("P", "consonant", "Panda", "Ko'rsatkich barmoq pastga qaratilgan."),
    ("Q", "consonant", "Qulf", "Ko'rsatkich va jimjiloq barmoqlar ko'tarilgan."),
    ("R", "consonant", "Raketa", "Ko'rsatkich va o'rta barmoqlar V shaklida."),
    ("S", "consonant", "Soat", "Barmoqlar ochiq, o'rta va nomsiz orasida bo'shliq."),
    ("T", "consonant", "Toshbaqa", "Bosh barmoq yuqoriga ko'tarilgan."),
    ("U", "vowel", "Uzum", "Qo'l silkitish harakati bilan ifodalanadi."),
    ("V", "consonant", "Velosiped", "Ikki barmoq V shaklida ko'tariladi."),
    ("X", "consonant", "Xo'roz", "Musht holati, bosh barmoq o'ng tomonda."),
    ("Y", "consonant", "Yo'lbars", "Ko'rsatkich barmoq oldinga qaratilgan."),
    ("Z", "consonant", "Zebra", "Musht holati, ko'rsatkich barmoq engashgan."),
    ("O'", "vowel", "O'rgimchak", "Qo'l pastga qaratilgan holda doira shakli."),
    ("G'", "consonant", "G'isht", "Bosh barmoq va jimjiloq ochiq, qolganlar yig'iq."),
    ("Sh", "consonant", "Shilliqqurt", "Ikkala kaft birlashtirilgan holda."),
    ("Ch", "consonant", "Chumoli", "Barmoq uchlari bir nuqtada yig'ilgan."),
    ("Ng", "consonant", "Bodring", "Ikkala qo'l birlashtirilgan holda yurak shakli."),
]

# slug, name, emoji, [(word, emoji, syllables)]
TOPICS = [
    ("tanishuv", "Tanishuv", "👋", [
        ("Salom", "👋", "sa-lom"), ("Xayr", "👋", "xayr"), ("Rahmat", "🙏", "rah-mat"),
        ("Iltimos", "🤲", "il-ti-mos"), ("Kechirasiz", "😔", "ke-chi-ra-siz"), ("Ha", "✅", "ha"),
        ("Yo'q", "❌", "yo'q"), ("Ismim", "🏷️", "is-mim"), ("Yosh", "🎂", "yosh"),
        ("Qayerdan", "📍", "qa-yer-dan"),
        ("Tanishganimdan xursandman", "🤝", "ta-nish-ga-nim-dan xur-sand-man"),
    ]),
    ("qarindoshlar", "Qarindoshlar", "👨‍👩‍👧‍👦", [
        ("Ona", "👩", "o-na"), ("Ota", "👨", "o-ta"), ("Aka", "👦", "a-ka"), ("Opa", "👧", "o-pa"),
        ("Bola", "👶", "bo-la"), ("Bobo", "👴", "bo-bo"), ("Buvi", "👵", "bu-vi"), ("Oila", "👨‍👩‍👧", "o-i-la"),
    ]),
    ("oziq-ovqat", "Oziq-ovqat", "🍎", [
        ("Olma", "🍎", "ol-ma"), ("Banan", "🍌", "ba-nan"), ("Choy", "🍵", "choy"),
        ("Palov", "🍚", "pa-lov"), ("Go'sht", "🥩", "go'sht"), ("Meva", "🍇", "me-va"), ("Sut", "🥛", "sut"),
    ]),
    ("sabzavotlar", "Sabzavotlar", "🥕", [
        ("Tarvuz", "🍉", "tar-vuz"), ("Qovun", "🍈", "qo-vun"), ("No'xat", "🫛", "no'-xat"),
        ("Jo'xori", "🌽", "jo'-xo-ri"), ("Sarimsoq piyoz", "🧄", "sa-rim-soq pi-yoz"),
        ("Lavlagi", "🫜", "lav-la-gi"), ("Rediska", "🌱", "re-dis-ka"), ("Turp", "🌱", "turp"),
        ("Sholg'om", "🌱", "shol-g'om"),
    ]),
    ("hayvonlar", "Hayvonlar", "🐶", [
        ("Mushuk", "🐱", "mu-shuk"), ("It", "🐕", "it"), ("Qush", "🐦", "qush"),
        ("Baliq", "🐟", "ba-liq"), ("Ot", "🐴", "ot"), ("Sigir", "🐄", "si-gir"),
    ]),
    ("ranglar", "Ranglar", "🎨", [
        ("Qizil", "🔴", "qi-zil"), ("Ko'k", "🔵", "ko'k"), ("Yashil", "🟢", "ya-shil"),
        ("Oq", "⚪", "oq"), ("Qora", "⚫", "qo-ra"), ("Sariq", "🟡", "sa-riq"),
        ("Pushti", "🩷", "push-ti"), ("Kulrang", "🩶", "kul-rang"), ("Binafsha", "🟣", "bi-naf-sha"),
    ]),
    ("raqamlar", "Raqamlar", "🔢", [
        ("Bir", "1️⃣", "bir"), ("Ikki", "2️⃣", "ik-ki"), ("Uch", "3️⃣", "uch"), ("To'rt", "4️⃣", "to'rt"),
        ("Besh", "5️⃣", "besh"), ("Olti", "6️⃣", "ol-ti"), ("Yetti", "7️⃣", "yet-ti"),
        ("Sakkiz", "8️⃣", "sak-kiz"), ("To'qqiz", "9️⃣", "to'q-qiz"), ("O'n", "🔟", "o'n"),
        ("Yigirma", "", "yi-gir-ma"), ("O'ttiz", "", "o't-tiz"), ("Qirq", "", "qirq"),
        ("Ellik", "", "el-lik"), ("Oltmish", "", "olt-mish"), ("Yetmish", "", "yet-mish"),
        ("Sakson", "", "sak-son"), ("To'qson", "", "to'q-son"), ("Yuz", "💯", "yuz"),
    ]),
    ("his-tuygular", "His-tuyg'ular", "😊", [
        ("Xursand", "😊", "xur-sand"), ("G'amgin", "😢", "g'am-gin"), ("Qo'rqinchli", "😨", "qo'r-qinch-li"),
        ("Hayron", "😲", "hay-ron"), ("Sevgi", "❤️", "sev-gi"), ("Charchagan", "😩", "char-cha-gan"),
    ]),
    ("kundalik-hayot", "Kundalik hayot", "🏠", [
        ("Uy", "🏠", "uy"), ("Maktab", "🏫", "mak-tab"), ("Ish", "💼", "ish"), ("Ovqat", "🍽️", "ov-qat"),
        ("Kitob", "📖", "ki-tob"), ("Telefon", "📱", "te-le-fon"), ("Mashina", "🚗", "ma-shi-na"),
        ("Do'kon", "🏪", "do'-kon"),
    ]),
    ("tabiat", "Tabiat", "🌿", [
        ("Quyosh", "☀️", "qu-yosh"), ("Oy", "🌙", "oy"), ("Yomg'ir", "🌧️", "yom-g'ir"),
        ("Gul", "🌸", "gul"), ("Daraxt", "🌳", "da-raxt"), ("Tog'", "⛰️", "tog'"),
    ]),
]

# The learning path. Keys match the website's localStorage ids ('1', 'cp1').
LETTERS_ORDER = [row[0] for row in ALPHABET]
UNITS = [
    {
        "title": "Bo'lim 1: Harflar",
        "description": "Daktil alifbosi harflarini to'liq o'rganish",
        "icon": "🅰️",
        "lessons": [
            ("1", "letters", "A, B harflari", "Daktil alifbosini boshlash", 10, "A,B"),
            ("2", "letters", "D, E harflari", "Navbatdagi harflar", 15, "D,E"),
            ("3", "letters", "F, G harflari", "Daktil davomi", 15, "F,G"),
            ("4", "letters", "H, I harflari", "Daktil davomi", 15, "H,I"),
            ("5", "letters", "J, K harflari", "Daktil davomi", 15, "J,K"),
            ("cp1", "checkpoint", "Birinchi sinov", "A dan K gacha", 30, ",".join(LETTERS_ORDER[:10])),
            ("6", "letters", "L, M harflari", "Daktil davomi", 15, "L,M"),
            ("7", "letters", "N, O harflari", "Daktil davomi", 15, "N,O"),
            ("8", "letters", "P, Q harflari", "Daktil davomi", 15, "P,Q"),
            ("9", "letters", "R, S harflari", "Daktil davomi", 15, "R,S"),
            ("10", "letters", "T, U harflari", "Daktil davomi", 15, "T,U"),
            ("cp2", "checkpoint", "Ikkinchi sinov", "L dan U gacha", 30, ",".join(LETTERS_ORDER[:20])),
            ("11", "letters", "V, X harflari", "Daktil davomi", 15, "V,X"),
            ("12", "letters", "Y, Z harflari", "Daktil davomi", 15, "Y,Z"),
            ("13", "letters", "O', G' harflari", "Maxsus harflar", 20, "O',G'"),
            ("14", "letters", "Sh, Ch harflari", "Qo'shma harflar", 20, "Sh,Ch"),
            ("15", "letters", "Ng harfi", "Oxirgi harf", 10, "Ng"),
            ("cp3", "checkpoint", "Yakuniy imtihon", "Barcha harflar bo'yicha", 100, ",".join(LETTERS_ORDER)),
        ],
    },
]


def _static_dir():
    return Path(settings.BASE_DIR) / 'static'


def _find(folder, stem, exts):
    """Return 'folder/<file>' for the first existing file matching stem (case-insensitive)."""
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
