"""The hierarchical LLM retrieval pipeline (no embeddings, no vector DB).

Ingestion (synchronous, for demo simplicity):
    PDF -> extract page text -> summarize each page -> summarize document

Answering:
    question
      -> pick the most relevant DOCUMENT   (cheap model, from doc summaries)
      -> pick the most relevant PAGES       (cheap model, from page summaries)
      -> expand each page by +/- CONTEXT_WINDOW
      -> send those pages' full text to the STRONG model for a cited answer
"""

import re

from django.conf import settings

from ..models import Document, Page, Question
from . import prompts
from .openrouter import chat
from .pdf import extract_pages

# Keep prompts a sane size for the demo.
MAX_PAGE_TEXT_FOR_SUMMARY = 6000
MAX_CONTEXT_CHARS = 60000


# --------------------------------------------------------------------------
# Ingestion
# --------------------------------------------------------------------------
def process_document(document: Document) -> None:
    """Extract, summarize per page, then summarize the whole document."""
    document.status = Document.STATUS_PROCESSING
    document.error = ""
    document.save(update_fields=["status", "error"])

    try:
        page_texts = extract_pages(document.file.path)
        total = len(page_texts)
        document.pages.all().delete()  # allow reprocessing

        page_summaries: list[str] = []
        for i, text in enumerate(page_texts, start=1):
            summary = _summarize_page(document.title, i, total, text)
            Page.objects.create(
                document=document, page_number=i, text=text, summary=summary
            )
            page_summaries.append(f"Page {i}: {summary}")

        document.summary = _summarize_document(document.title, page_summaries)
        document.status = Document.STATUS_READY
        document.save(update_fields=["summary", "status"])
    except Exception as exc:  # keep the demo forgiving
        document.status = Document.STATUS_FAILED
        document.error = str(exc)
        document.save(update_fields=["status", "error"])
        raise


def _summarize_page(title: str, page_number: int, page_count: int, text: str) -> str:
    if not text.strip():
        return "(no extractable text on this page)"
    prompt = prompts.render(
        "page_summary",
        title=title,
        page_number=page_number,
        page_count=page_count,
        text=text[:MAX_PAGE_TEXT_FOR_SUMMARY],
    )
    return chat(prompt, settings.RETRIEVAL_MODEL, max_tokens=300)


def _summarize_document(title: str, page_summaries: list[str]) -> str:
    joined = "\n".join(page_summaries)[:MAX_CONTEXT_CHARS]
    prompt = prompts.render("document_summary", title=title, page_summaries=joined)
    return chat(prompt, settings.RETRIEVAL_MODEL, max_tokens=500)


# --------------------------------------------------------------------------
# Answering
# --------------------------------------------------------------------------
def answer_question(question_text: str) -> Question:
    docs = list(Document.objects.filter(status=Document.STATUS_READY))
    if not docs:
        return Question.objects.create(
            text=question_text,
            answer="No processed documents yet. Upload a PDF and wait for it to be ready.",
            selected_pages=[],
        )

    document = _select_document(question_text, docs)
    page_numbers = _select_pages(question_text, document)
    context_pages = _expand(page_numbers, document, settings.CONTEXT_WINDOW)
    answer = _generate_answer(question_text, document, context_pages)

    return Question.objects.create(
        text=question_text,
        answer=answer,
        selected_document=document,
        selected_pages=context_pages,
    )


def _select_document(question: str, docs: list[Document]) -> Document:
    if len(docs) == 1:
        return docs[0]
    listing = "\n\n".join(f"[{d.id}] {d.title}\n{d.summary}" for d in docs)
    prompt = prompts.render("select_document", question=question, documents=listing)
    reply = chat(prompt, settings.RETRIEVAL_MODEL, max_tokens=20)

    valid = {d.id: d for d in docs}
    for match in re.findall(r"\d+", reply):
        if int(match) in valid:
            return valid[int(match)]
    return docs[0]  # fallback


def _select_pages(question: str, document: Document) -> list[int]:
    pages = list(document.pages.all())
    if not pages:
        return []
    listing = "\n".join(f"Page {p.page_number}: {p.summary}" for p in pages)
    prompt = prompts.render("select_pages", question=question, page_summaries=listing)
    reply = chat(prompt, settings.RETRIEVAL_MODEL, max_tokens=40)

    valid = {p.page_number for p in pages}
    chosen: list[int] = []
    for match in re.findall(r"\d+", reply):
        n = int(match)
        if n in valid and n not in chosen:
            chosen.append(n)
    # Fallback: if the model returned nothing useful, take the first page.
    return chosen[:5] or [pages[0].page_number]


def _expand(page_numbers: list[int], document: Document, window: int) -> list[int]:
    if not page_numbers:
        return []
    valid = set(document.pages.values_list("page_number", flat=True))
    expanded: set[int] = set()
    for n in page_numbers:
        for p in range(n - window, n + window + 1):
            if p in valid:
                expanded.add(p)
    return sorted(expanded)


def _generate_answer(question: str, document: Document, page_numbers: list[int]) -> str:
    if not page_numbers:
        return "I couldn't find relevant pages in the selected document."

    pages = document.pages.filter(page_number__in=page_numbers).order_by("page_number")
    blocks, used = [], 0
    for p in pages:
        block = f"--- Page {p.page_number} ---\n{p.text or '(no text)'}\n"
        if used + len(block) > MAX_CONTEXT_CHARS and blocks:
            break
        blocks.append(block)
        used += len(block)

    prompt = prompts.render(
        "answer", title=document.title, context="\n".join(blocks), question=question
    )
    return chat(prompt, settings.ANSWER_MODEL, max_tokens=1200)
