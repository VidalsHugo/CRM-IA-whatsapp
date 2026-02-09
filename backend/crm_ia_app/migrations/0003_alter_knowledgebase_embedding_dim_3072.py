from django.db import migrations, models

try:
    from pgvector.django import VectorField
except ImportError:  # pragma: no cover - optional dependency
    VectorField = None


class Migration(migrations.Migration):
    dependencies = [
        ("crm_ia_app", "0002_alter_knowledgebase_embedding"),
    ]

    operations = [
        migrations.AlterField(
            model_name="knowledgebase",
            name="embedding",
            field=VectorField(dimensions=3072, null=True)
            if VectorField is not None
            else models.JSONField(blank=True, null=True),
        ),
    ]
