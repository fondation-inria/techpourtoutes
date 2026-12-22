from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("techpourtoutes", "0092_training_ambassadors_leave_the_pro_role"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="training_ambassador_status",
            field=models.CharField(
                blank=True,
                choices=[
                    ("pending", "En attente"),
                    ("approved", "Validée"),
                    ("rejected", "Refusée"),
                ],
                max_length=8,
                verbose_name="demande d'ambassadorat",
            ),
        ),
    ]
