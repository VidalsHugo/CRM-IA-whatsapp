from __future__ import annotations

from django.core.management.base import BaseCommand

from crm_ia_app.models import KnowledgeBase
from crm_ia_app.rag.embeddings import generate_embedding


SEED_DOCS = [
    {
        "title": "Sobre a Clinica",
        "content": (
            "Somos a Clinica Vida Plena, uma empresa medica com foco em atendimento "
            "humanizado e telemedicina. Atendemos consultas presenciais e online."
        ),
        "source": "institucional",
    },
    {
        "title": "Quem sou eu (assistente)",
        "content": (
            "Sou a assistente virtual da Clinica Vida Plena. Estou aqui para "
            "ajudar com informacoes sobre consultas, especialidades, horarios, "
            "precos, convenios e agendamentos."
        ),
        "source": "institucional",
    },
    {
        "title": "Especialidades",
        "content": (
            "Atendemos clinica geral, cardiologia, dermatologia, ginecologia, "
            "ortopedia, pediatria e psiquiatria. Consulte disponibilidade por WhatsApp."
        ),
        "source": "faq",
    },
    {
        "title": "Horarios de Atendimento",
        "content": (
            "Segunda a sexta: 08:00–20:00. Sabado: 08:00–12:00. "
            "Domingo e feriados: fechado."
        ),
        "source": "faq",
    },
    {
        "title": "Agendamento de Consulta",
        "content": (
            "Agende informando especialidade, data e horario no formato YYYY-MM-DD HH:MM. "
            "Confirmamos por WhatsApp e enviamos lembrete."
        ),
        "source": "faq",
    },
    {
        "title": "Telemedicina",
        "content": (
            "Consultas online sao realizadas via video. O link e enviado 30 minutos antes. "
            "E necessario estar com documento e ambiente silencioso."
        ),
        "source": "manual-interno",
    },
    {
        "title": "Planos e Precos",
        "content": (
            "Consulta particular: R$ 250. Retorno em ate 30 dias: gratuito. "
            "Pacote de acompanhamento mensal: R$ 790."
        ),
        "source": "faq",
    },
    {
        "title": "Tabela de Precos (servicos)",
        "content": (
            "Clinica Vida Plena - tabela resumida de precos:\n"
            "Consulta clinica geral: R$ 250\n"
            "Consulta cardiologia: R$ 320\n"
            "Consulta dermatologia: R$ 300\n"
            "Consulta ginecologia: R$ 280\n"
            "Consulta ortopedia: R$ 310\n"
            "Consulta pediatria: R$ 260\n"
            "Telemedicina: R$ 200\n"
            "Retorno em ate 30 dias: gratuito\n"
            "Exames laboratoriais (basico): a partir de R$ 90"
        ),
        "source": "financeiro",
    },
    {
        "title": "Convenios Aceitos",
        "content": (
            "Aceitamos os convenios AlfaSaude, MedPlus, VidaTotal e UniCare. "
            "Consulte cobertura e carencia."
        ),
        "source": "faq",
    },
    {
        "title": "Tabela de Convenios e Cobertura",
        "content": (
            "Convenios aceitos e cobertura basica:\n"
            "AlfaSaude: consultas clinica geral e pediatria\n"
            "MedPlus: consultas e exames basicos\n"
            "VidaTotal: consultas todas as especialidades\n"
            "UniCare: consultas e telemedicina\n"
            "Nao aceitamos: PlanVida, SaudeMax."
        ),
        "source": "financeiro",
    },
    {
        "title": "Reembolso e Faturas",
        "content": (
            "Reembolso: emitimos recibo e nota fiscal em ate 48 horas. "
            "Faturas: disponiveis por email ou retirada presencial. "
            "Para segunda via, informe CPF e data da consulta."
        ),
        "source": "financeiro",
    },
    {
        "title": "Documentos Necessarios",
        "content": (
            "Para atendimento: documento com foto, cartao do convenio (se houver) "
            "e exames anteriores relevantes."
        ),
        "source": "faq",
    },
    {
        "title": "Politica de Cancelamento",
        "content": (
            "Cancelamentos com ate 12 horas de antecedencia nao geram taxa. "
            "Apos esse prazo, pode haver cobranca de 30%."
        ),
        "source": "faq",
    },
    {
        "title": "Exames e Resultados",
        "content": (
            "Resultados de exames ficam disponiveis em ate 5 dias uteis. "
            "Envie solicitacao pelo WhatsApp para consulta."
        ),
        "source": "faq",
    },
    {
        "title": "Urgencias e Emergencias",
        "content": (
            "Nao atendemos emergencias graves. Em casos de dor intensa, falta de ar "
            "ou perda de consciencia, ligue 192 imediatamente."
        ),
        "source": "orientacao",
    },
    {
        "title": "Privacidade e LGPD",
        "content": (
            "Seus dados medicos sao tratados conforme a LGPD. "
            "Compartilhamos informacoes apenas com autorizacao do paciente."
        ),
        "source": "politica",
    },
    {
        "title": "Remarcacao",
        "content": (
            "Remarcacoes sao permitidas ate 4 horas antes do horario marcado. "
            "Informe um novo horario desejado."
        ),
        "source": "faq",
    },
    {
        "title": "Atendimento Pediatrico",
        "content": (
            "Pediatria atende de 0 a 14 anos. Necessario acompanhante responsavel."
        ),
        "source": "faq",
    },
    {
        "title": "Suporte ao Paciente",
        "content": (
            "Para suporte, descreva sua duvida e informe se ja e paciente. "
            "Abrimos um ticket e retornamos em ate 2 horas uteis."
        ),
        "source": "faq",
    },
]


class Command(BaseCommand):
    help = "Cria documentos ficticios na base de conhecimento com embeddings."

    def handle(self, *args, **options):
        created = 0
        for doc in SEED_DOCS:
            embedding = generate_embedding(doc["content"])
            KnowledgeBase.objects.update_or_create(
                title=doc["title"],
                defaults={
                    "content": doc["content"],
                    "source": doc["source"],
                    "metadata": {"seed": True, "domain": "medica"},
                    "embedding": embedding,
                },
            )
            created += 1

        self.stdout.write(self.style.SUCCESS(f"Seed concluido: {created} documentos criados."))
