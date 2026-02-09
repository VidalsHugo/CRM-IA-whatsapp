from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    dependencies = [
        ("crm_ia_app", "0003_alter_knowledgebase_embedding_dim_3072"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="appointment",
            constraint=models.UniqueConstraint(
                fields=["scheduled_at"],
                condition=Q(status__in=["pending", "confirmed"]),
                name="uniq_active_appointment_slot",
            ),
        ),
    ]
