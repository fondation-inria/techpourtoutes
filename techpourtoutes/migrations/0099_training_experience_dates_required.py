from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("techpourtoutes", "0098_date_undated_training_experiences"),
    ]

    operations = [
        migrations.AlterField(
            model_name="trainingexperience",
            name="start_date",
            field=models.DateField(verbose_name="date de début"),
        ),
        migrations.AlterField(
            model_name="trainingexperience",
            name="end_date",
            field=models.DateField(verbose_name="date de fin"),
        ),
    ]
