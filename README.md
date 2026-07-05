# Manual QA — hierarchical LLM document intelligence (demo)

Upload product-manual PDFs and ask questions about them. Instead of embeddings
and a vector database, this demo uses **hierarchical LLM retrieval**: cheap
models summarize and narrow down, a stronger model writes the final cited answer.

> This is a demo (for a YouTube walkthrough), not a production app. Processing is
> synchronous, there's no auth, and everything runs on SQLite.

## How it works

**Ingestion** (runs synchronously when you upload):

```
PDF → extract page text (PyMuPDF) → summarize each page → summarize the document
```

**Answering a question:**

```
question
  → send all DOCUMENT summaries to the cheap model → pick the best document
  → send that doc's PAGE summaries to the cheap model → pick the best pages
  → expand each page by ±2 pages for context
  → send those pages' full text to the strong model → cited answer
```

No embeddings, no vector store — just summaries + LLM reasoning.

## Tech

- Django 5 + SQLite + HTML templates (Tailwind via CDN)
- [OpenRouter](https://openrouter.ai) for **all** LLM calls
- PyMuPDF for text extraction, httpx for HTTP

Default models (configurable in `config/settings.py` or via env):

| Role | Model |
|------|-------|
| Summarization + retrieval | `google/gemini-2.0-flash-001` |
| Final answer | `anthropic/claude-3.5-sonnet` |

## Setup

You need an OpenRouter API key: https://openrouter.ai/keys

```bash
# 1. Configure your key
cp .env.example .env
# edit .env and set OPENROUTER_API_KEY=...

# 2. Install deps + run  (uv — recommended)
uv sync
uv run python manage.py migrate
uv run python manage.py runserver
```

Prefer plain pip? 

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000 — upload a PDF, wait for **ready**, then go to **Ask**.

## Project layout

```
config/                 Django project (settings, urls, wsgi)
manuals_app/            the app
  models.py             Document, Page, Question
  views.py              home / document detail / ask
  forms.py              upload + ask forms
  services/
    openrouter.py       OpenRouter client (all LLM calls)
    pdf.py              PyMuPDF text extraction
    prompts.py          loads prompt templates
    pipeline.py         ingestion + hierarchical retrieval
prompts/                prompt templates (edit these freely)
  page_summary.txt
  document_summary.txt
  select_document.txt
  select_pages.txt
  answer.txt
```

## Pages

- **/** — upload a PDF, see documents + processing status
- **/documents/<id>/** — document summary + per-page summaries
- **/ask/** — ask a question; see the answer, the selected document, the pages
  used, and citations

## Notes & knobs

- `RETRIEVAL_MODEL`, `ANSWER_MODEL`, `CONTEXT_WINDOW` are configurable via `.env`.
- If `OPENROUTER_API_KEY` is missing, you get a clear error instead of a crash.
- Uploaded files land in `media/manuals/`. Sample PDFs live in `manuals/`.
- Admin (optional): `uv run python manage.py createsuperuser` → `/admin/`.
