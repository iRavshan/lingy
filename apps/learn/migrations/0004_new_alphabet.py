"""
Uzbek Latin alphabet of 2026: o', g', sh, ch → ö, ğ, ş, ç; "ng" is no longer a letter.

Updates the rows that already exist (including words added in the admin). On a new
database 0003 has loaded the content in the new spelling and nothing changes here.
Media paths are left alone: the files keep their names.
"""
import re

from django.db import migrations

NEW = {"o'": 'ö', "g'": 'ğ', 'sh': 'ş', 'ch': 'ç'}


def new_letter(match):
    letter = NEW[match.group().lower()]
    return letter.upper() if match.group()[0].isupper() else letter


def respell(text):
    text = re.sub(r"([OoGg])[ʻʼ‘’`´]", r"\1'", text)
    return re.sub(r"[og]'|sh|ch", new_letter, text, flags=re.IGNORECASE)


FIELDS = {
    'Letter': ['letter', 'word', 'description'],
    'Topic': ['name'],
    'Word': ['word', 'syllables'],
    'Unit': ['title', 'description'],
    'Lesson': ['title', 'description', 'letters'],
}


def forwards(apps, schema_editor):
    apps.get_model('learn', 'Letter').objects.filter(letter__iexact='ng').delete()

    Lesson = apps.get_model('learn', 'Lesson')
    for lesson in Lesson.objects.all():
        letters = [part.strip() for part in lesson.letters.split(',') if part.strip()]
        kept = [part for part in letters if part.lower() != 'ng']
        if kept == letters:
            continue
        if kept:
            lesson.letters = ','.join(kept)
            lesson.save(update_fields=['letters'])
        else:
            # The "Ng" lesson; XP already earned stays in the user's profile
            lesson.delete()
    Lesson.objects.filter(key='14', description="Qo'shma harflar").update(description='Maxsus harflar')

    for model, fields in FIELDS.items():
        for obj in apps.get_model('learn', model).objects.all():
            changed = []
            for field in fields:
                old = getattr(obj, field)
                new = respell(old)
                if new != old:
                    setattr(obj, field, new)
                    changed.append(field)
            if changed:
                obj.save(update_fields=changed)


class Migration(migrations.Migration):

    dependencies = [
        ('learn', '0003_seed_content'),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
