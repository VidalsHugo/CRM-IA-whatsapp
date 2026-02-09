from __future__ import annotations

from django.core.management.base import BaseCommand

from crm_ia_app.models import KnowledgeBase
from crm_ia_app.rag.embeddings import generate_embedding


class Command(BaseCommand):
    help = "Regera embeddings da base de conhecimento."

    def add_arguments(self, parser):
        parser.add_argument(
            "--all",
            action="store_true",
            help="Regerar embeddings de todos os registros (inclusive os que ja possuem).",
        )

    def handle(self, *args, **options):
        regenerate_all = options["all"]
        qs = KnowledgeBase.objects.all()
        if not regenerate_all:
            qs = qs.filter(embedding__isnull=True)

        total = qs.count()
        updated = 0
        for doc in qs:
            embedding = generate_embedding(doc.content)
            if embedding is None:
                self.stdout.write(
                    self.style.WARNING(f"Embedding falhou para id={doc.id} ({doc.title})")
                )
                continue
            doc.embedding = embedding
            doc.save(update_fields=["embedding"])
            updated += 1

        self.stdout.write(
            self.style.SUCCESS(f"Embeddings atualizados: {updated}/{total}.")
        )
