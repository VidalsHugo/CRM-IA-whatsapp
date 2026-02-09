# CRM IA — Documentação (PT-BR)

Este projeto implementa um atendimento via WhatsApp com agentes especializados (LangGraph), LLM, RAG e agendamento persistido no PostgreSQL.

---

**Sumário**
1. Visão Geral
2. Arquitetura
3. Fluxo de Mensagens (Webhook)
4. APIs / Endpoints
5. LLM e RAG
6. Agendamento
7. Observabilidade e Logs

---

**Visão Geral**

O sistema recebe mensagens do WhatsApp (via WAHA), classifica a intenção com LLM e roteia para agentes especializados:
- Atendimento inicial (Reception)
- Agendamento (Scheduling)
- Informações médicas (Medical Info)
- Financeiro / convênios (Finance)
- Fallback

O estado de conversa fica no Redis, o histórico e agendamentos ficam no PostgreSQL, e o conteúdo consultivo vem da base RAG.

---

**Arquitetura**

Componentes principais:
- **Django**: API HTTP e orquestração do fluxo.
- **LangGraph**: grafo principal de roteamento por intenção.
- **Redis**: estado de conversa e deduplicação de eventos.
- **PostgreSQL + pgvector**: dados persistentes e embeddings.
- **WAHA**: integração WhatsApp HTTP API.
- **Celery**: envio assíncrono de mensagens para o WhatsApp.

Fluxo macro (alto nível):
1. Mensagem chega no webhook (`/webhook/whatsapp`).
2. Payload é normalizado (telefone, texto, nome).
3. Conversa e histórico são atualizados.
4. O grafo LangGraph classifica intenção e roteia para o agente certo.
5. O agente responde (com LLM e/ou RAG).
6. A resposta é salva e enviada via WAHA.

---

**Fluxo de Mensagens (Webhook)**

Endpoint principal:
- `POST /webhook/whatsapp`

Responsabilidades:
- Deduplicar eventos (Redis).
- Ignorar mensagens `fromMe` ou `status@broadcast`.
- Resolver `@lid` para `@c.us` via WAHA quando necessário.
- Persistir mensagens e conversa.
- Executar grafo e enviar resposta.

Observação: mensagens são processadas apenas quando `event="message"` ou sem `event`.

---

**APIs / Endpoints**

Todas as rotas estão em `backend/crm_ia_app/urls.py`.

- **Webhook WhatsApp**
  - `POST /webhook/whatsapp`
  - Recebe eventos da WAHA.

- **Processo de chat (teste local)**
  - `POST /chat/process`
  - Envia uma mensagem via API, sem depender do WhatsApp.
  - Exemplo de body:
    ```json
    {
      "phone": "5511999999999",
      "message": "Quero agendar uma consulta"
    }
    ```

- **Detalhe de conversa**
  - `GET /conversations/{conversation_id}`
  - Retorna mensagens armazenadas.

- **Disponibilidade por data**
  - `GET /appointments/available?date=YYYY-MM-DD`
  - Retorna slots livres para o dia.

---

**LLM e RAG**

Seleção do provedor via `.env`:
- `LLM_PROVIDER=gemini|grok|groq`

Variáveis comuns:
- `GEMINI_API_KEY`
- `GROK_API_KEY`
- `GROQ_API_KEY`
- `GEMINI_EMBEDDING_MODEL` (default: `text-embedding-004`)
- `GEMINI_BASE_URL` (opcional)

RAG:
- Conteúdo fica na tabela `crm_ia_app_knowledgebase`.
- O comando `seed_knowledge` preenche conteúdo fictício.
- `rebuild_embeddings` gera embeddings para busca semântica.

Comandos úteis:
- `docker compose exec backend python manage.py seed_knowledge`
- `docker compose run --rm backend python manage.py rebuild_embeddings`

---

**Agendamento**

Regras principais:
- O usuário **pede** horários disponíveis → o agente consulta o PostgreSQL.
- Se o usuário **propõe data/hora** → o agente valida disponibilidade e pede confirmação.
- Só **salva no banco** após confirmação explícita.
- O ano/mês padrão sempre é o atual, a menos que o usuário indique outro.

Persistência:
- Tabela: `crm_ia_app_appointment`
- Restrição de unicidade para evitar conflitos de horário.

Consulta de agendamentos:
```sql
SELECT id, customer_id, scheduled_at, status, notes, created_at
FROM crm_ia_app_appointment
ORDER BY scheduled_at DESC;
```

---

**Observabilidade e Logs**

Logs importantes:
- `webhook.received`, `webhook.inbound`, `webhook.bot_result`
- `agent.route`, `agent.respond`
- `scheduling.*` (parse, disponibilidade, confirmação)

Exemplo:
- `docker compose logs backend | Select-String scheduling`

---