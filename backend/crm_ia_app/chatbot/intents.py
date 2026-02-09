from __future__ import annotations


def classify_intent_basic(message: str) -> str:
    text = (message or "").lower()
    if any(word in text for word in ["agendar", "agenda", "horario", "marcar", "consulta"]):
        return "SCHEDULING"
    if any(
        word in text
        for word in ["convenio", "convênio", "plano", "preco", "preço", "valor", "reembolso", "fatura"]
    ):
        return "FINANCE"
    if any(
        word in text
        for word in ["exame", "exames", "preparo", "pos", "pós", "sintoma", "sintomas", "dor", "orientacao"]
    ):
        return "MEDICAL_INFO"
    if any(word in text for word in ["humano", "atendente", "pessoa"]):
        return "HUMANO"
    return "RECEPTION"
