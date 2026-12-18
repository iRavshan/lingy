from django.db import migrations


def load(apps, schema_editor):
    from apps.learn.content import seed
    seed(
        apps.get_model('learn', 'Letter'),
        apps.get_model('learn', 'Topic'),
        apps.get_model('learn', 'Word'),
        apps.get_model('learn', 'Unit'),
        apps.get_model('learn', 'Lesson'),
    )


class Migration(migrations.Migration):

    dependencies = [
        ('learn', '0002_unit_alter_letter_options_alter_topic_options_and_more'),
    ]

    operations = [
        migrations.RunPython(load, migrations.RunPython.noop),
    ]
