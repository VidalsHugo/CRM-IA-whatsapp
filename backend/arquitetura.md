# Arquitetura Completa — Chatbot CRM com IA

## Visão Geral

Sistema de **Chatbot CRM** com **IA**, **RAG** e **workflows automáticos**, usando **Django + React + PostgreSQL**, com **LangGraph** para orquestração e **Redis** para performance e estado.

---

## Diagrama de Alto Nível

```
[ Usuário (WhatsApp) ]
          |
          v
[ WhatsApp Evolution API ]
          |
          | Webhook (mensagens)
          v
[ Django API ]
          |
          | invoca
          v
[ LangGraph (Orquestrador IA) ]
          |
          |-----------------------------|
          v                             v
[ RAG Engine ]               [ Workflows ]
          |                             |
          v                             v
[ PostgreSQL + pgvector ]     [ Celery Tasks ]
          |                             |
          v                             v
[ Base de Conhecimento ]      [ Redis Broker ]
          |
          v
[ LLM (OpenAI / Azure / Local) ]
```

[ Usuário ]
|
v
[ React (Chat + CRM UI) ]
|
|  REST / WebSocket
v
[ Django API ]
|
|  invoca
v
[ LangGraph (Orquestrador IA) ]
|
|-----------------------------|
v                             v
[ RAG Engine ]               [ Workflows ]
|                             |
v                             v
[ PostgreSQL + pgvector ]     [ Celery Tasks ]
|                             |
v                             v
[ Base de Conhecimento ]      [ Redis Broker ]
|
v
[ LLM (OpenAI / Azure / Local) ]

```

---

## Camadas do Sistema

### 1. Canal de Entrada — WhatsApp (Evolution API)

**Responsabilidades:**
- Receber mensagens de clientes via WhatsApp
- Enviar respostas automáticas
- Manter sessões de conversa
- Gerenciar múltiplos números/instâncias

**Tecnologia:**
- WhatsApp Evolution API
- Webhooks HTTP

**Observação:**
O WhatsApp substitui o chat web como principal canal de entrada do CRM.

---

### 2. Backend — Django API

**Responsabilidades:**
- Receber webhooks da Evolution API
- Normalizar mensagens do WhatsApp
- Autenticação interna e multi-tenant
- Persistência no PostgreSQL
- Ponte entre WhatsApp e LangGraph

**Principais endpoints:**
- `POST /webhook/whatsapp`
- `POST /chat/process`
- `GET /conversations/{id}`

---

### 3. Orquestração IA — LangGraph
**Função:** cérebro do chatbot

**O que controla:**
- Classificação de intenção
- Decisão de fluxo
- Execução de ações
- Retorno ao usuário

**Exemplo de nós do grafo:**
- `classify_intent`
- `rag_search`
- `create_ticket`
- `schedule_appointment`
- `escalate_human`
- `final_response`

**Estado mantido:**
- user_id
- intent
- sentiment
- contexto
- ids de ticket/agendamento

---

### 4. RAG — Retrieval-Augmented Generation

**Pipeline:**
1. Recebe pergunta
2. Gera embedding
3. Busca similaridade
4. Recupera documentos
5. Injeta contexto no prompt

**Armazenamento:**
- PostgreSQL + pgvector

**Conteúdos:**
- FAQs
- Manuais
- Políticas
- Histórico relevante

---

### 5. Banco de Dados — PostgreSQL

**Dados persistentes (fonte da verdade):**
- Clientes
- Conversas
- Mensagens
- Tickets
- Agendamentos
- Logs e auditoria

**Tabelas principais:**
- customers
- conversations
- messages
- tickets
- appointments
- knowledge_base

---

### 6. Redis (Camada de Performance)

**Usos:**
- Cache de respostas RAG
- Estado temporário do LangGraph
- Rate limit
- Locks de agendamento
- Broker do Celery
- Pub/Sub para WebSocket

**Características:**
- Dados voláteis
- TTL configurável

---

### 7. Celery (Processamento Assíncrono)

**Responsabilidades:**
- Envio de e-mails
- Notificações
- Integrações externas
- Processos demorados

**Fluxo:**
```

Django → Redis → Celery Worker → PostgreSQL / APIs externas

```

---

### 8. LLM (Modelo de Linguagem)

**Opções:**
- OpenAI / Azure OpenAI
- Modelo local (Ollama)

**Usado para:**
- Classificação de intenção
- Análise de sentimento
- Respostas naturais
- Decisão contextual

---

## Fluxo Completo de uma Mensagem

1. Cliente envia mensagem no WhatsApp
2. Evolution API chama webhook do Django
3. Django normaliza a mensagem
4. LangGraph decide o fluxo
5. Redis carrega estado curto
6. RAG busca contexto (se necessário)
7. LLM gera resposta
8. Workflows executam ações (ticket/agendamento)
9. Django envia resposta para Evolution API
10. Mensagem é entregue ao cliente no WhatsApp

---

## Características da Arquitetura

- Escalável
- Modular
- Orientada a eventos
- Pronta para SaaS multi-tenant
- Observável e auditável

---

## Stack Final Resumida

**Frontend:** React

**Backend:** Django + DRF

**IA:** LangGraph + LLM

**RAG:** PostgreSQL + pgvector

**Async:** Celery + Redis

**Banco:** PostgreSQL

---

## Resultado
Este sistema não é apenas um chatbot — é um **CRM inteligente**, capaz de **entender**, **decidir** e **agir** automaticamente.

```
--------------------------------------------

ROADMAP COMPLETO — Chatbot CRM com IA (WhatsApp + RAG + Workflows)
🔹 FASE 0 — Definição mínima (ANTES de codar)

🎯 Objetivo do MVP

Atendimento via WhatsApp

FAQ + suporte

Criar ticket

Agendamento simples

📌 Decisões técnicas (já definidas)

Django + DRF

PostgreSQL + pgvector

Redis

Celery

LangGraph

WhatsApp Evolution API

OpenAI / Azure / Local

✔️ Só siga adiante quando isso estiver claro.

🔹 FASE 1 — Infraestrutura base
1️⃣ Criar repositório e estrutura
backend/
  ├── core/
  ├── crm/
  ├── chatbot/
  ├── workflows/
  ├── rag/
  ├── integrations/

2️⃣ Subir serviços locais (Docker)

PostgreSQL

Redis

Evolution API

✔️ Testar conexões básicas

3️⃣ Criar projeto Django
django-admin startproject config


Adicionar:

Django REST Framework

CORS

dotenv

🔹 FASE 2 — Banco de Dados (fundação do CRM)
4️⃣ Modelar entidades principais

Crie models para:

Customer

Conversation

Message

Ticket

Appointment

KnowledgeBase

👉 Sem IA ainda.

5️⃣ Ativar pgvector
CREATE EXTENSION vector;


Criar tabela de documentos com embeddings.

🔹 FASE 3 — Integração WhatsApp (CRÍTICO)
6️⃣ Subir WhatsApp Evolution API

Criar instância

Conectar número

Testar envio de mensagem

7️⃣ Criar webhook no Django

Endpoint:

POST /webhook/whatsapp


Responsabilidades:

Receber mensagem

Identificar cliente (telefone)

Criar/atualizar conversa

Salvar mensagem

✔️ Teste: mensagem WhatsApp → salva no banco

🔹 FASE 4 — Redis (estado + performance)
8️⃣ Configurar Redis

Usar para:

Estado de conversa

Rate limit

Locks de agenda

Criar convenção de keys:

conversation:{id}
rate:{phone}
lock:appointment:{datetime}

🔹 FASE 5 — LangGraph (cérebro do sistema)
9️⃣ Definir estado do bot
BotState:
- phone
- intent
- message
- sentiment
- context
- ticket_id
- appointment_id

🔟 Criar grafo inicial (simples)

Nós:

classify_intent

faq_response

create_ticket

schedule

fallback

✔️ Sem RAG ainda.

🔹 FASE 6 — IA básica (sem RAG)
1️⃣1️⃣ Integrar LLM

Usar para:

Classificação de intenção

Geração de resposta simples

Exemplo de intents:

FAQ

SUPORTE

AGENDAMENTO

HUMANO

1️⃣2️⃣ Responder pelo WhatsApp

LangGraph retorna texto

Django envia para Evolution API

🎉 Bot funcional (nível 1)

🔹 FASE 7 — RAG (conhecimento real)
1️⃣3️⃣ Criar base de conhecimento

FAQs

PDFs

Textos

Gerar embeddings e salvar no Postgres.

1️⃣4️⃣ Implementar RAG Node

Busca vetorial

Injeção de contexto

Prompt controlado

✔️ Só ativa RAG para intent = FAQ

🔹 FASE 8 — Workflows automáticos
1️⃣5️⃣ Tickets automáticos

Criar ticket no fluxo de suporte

Definir prioridade

Confirmar ao usuário

1️⃣6️⃣ Agendamento automático

Fluxo:

Perguntar data

Ver disponibilidade

Lock Redis

Criar appointment

Confirmar

🔹 FASE 9 — Celery (produção real)
1️⃣7️⃣ Configurar Celery + Redis

Mover para async:

Envio de mensagens

Notificações

Integrações externas

🔹 FASE 10 — Observabilidade e controle
1️⃣8️⃣ Logs e auditoria

Salvar:

Decisões do bot

Fluxos executados

Erros

Tempo de resposta

1️⃣9️⃣ Fallback humano

Marcar conversa como “humano”

Parar bot

Direcionar para atendente

🔹 FASE 11 — Segurança e escala
2️⃣0️⃣ Rate limit

Mensagens por minuto

Proteção contra abuso

2️⃣1️⃣ Multi-tenant

Empresa A / Empresa B

Isolamento de dados

Números WhatsApp distintos

🔹 FASE 12 — Produção
2️⃣2️⃣ Deploy

Backend: VM / Kubernetes

Redis gerenciado

Postgres gerenciado

Secrets seguros