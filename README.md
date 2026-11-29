# AI Support & Automation Platform

An end-to-end customer support automation platform built with FastAPI, OpenAI API, PostgreSQL, n8n, and Docker. It receives customer inquiries, validates incoming payloads, classifies intent and CRM escalation needs via LLM (with safe fallback), stores ticket history in PostgreSQL, and routes workflows through n8n.

## Architecture

`text
Customer / Webhook
       │
       ▼
      n8n (Workflow Automation)
       │  POST /support
       ▼
    FastAPI (Validation & Orchestration)
       ├──► OpenAI API (Intent & CRM Classification + Fallback)
       └──► PostgreSQL (Ticket History & Audit Log)
