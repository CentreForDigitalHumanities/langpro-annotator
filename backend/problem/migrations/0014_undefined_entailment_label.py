from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("problem", "0013_usedknowledgebaseitem"),
    ]

    operations = [
        migrations.AlterField(
            model_name="problem",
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
        migrations.AlterField(
            model_name="problem",
            name="langpro_prediction",
            field=models.CharField(
                blank=True,
                choices=[
                    ("neutral", "Neutral"),
                    ("entailment", "Entailment"),
                    ("contradiction", "Contradiction"),
                    ("conflict", "Conflict"),
                    ("unknown", "Undefined"),
                ],
                default=None,
                max_length=255,
                null=True,
            ),
        ),
    ]
