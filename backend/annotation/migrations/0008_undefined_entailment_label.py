from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("annotation", "0007_statusannotation"),
    ]

    operations = [
        migrations.AlterField(
            model_name="problemannotation",
            name="entailment_label",
            field=models.CharField(
                choices=[
                    ("neutral", "Neutral"),
                    ("entailment", "Entailment"),
                    ("contradiction", "Contradiction"),
                    ("conflict", "Conflict"),
                    ("unknown", "Undefined"),
                ],
                default="unknown",
                max_length=255,
            ),
        ),
    ]
