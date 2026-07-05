from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from .forms import AskForm, UploadForm
from .models import Document, Question
from .services.openrouter import OpenRouterError
from .services.pipeline import answer_question, process_document


def home(request):
    """Upload form + list of documents with status."""
    if request.method == "POST":
        form = UploadForm(request.POST, request.FILES)
        if form.is_valid():
            document = form.save()
            # Synchronous processing (demo). This blocks until the PDF is done.
            try:
                process_document(document)
                messages.success(request, f"Processed “{document.title}”.")
            except OpenRouterError as exc:
                messages.error(request, f"LLM error: {exc}")
            except Exception as exc:  # noqa: BLE001
                messages.error(request, f"Failed to process document: {exc}")
            return redirect("home")
    else:
        form = UploadForm()

    return render(
        request,
        "manuals_app/home.html",
        {"form": form, "documents": Document.objects.all()},
    )


def document_detail(request, pk):
    document = get_object_or_404(Document, pk=pk)
    return render(
        request,
        "manuals_app/document_detail.html",
        {"document": document, "pages": document.pages.all()},
    )


def ask(request):
    form = AskForm(request.POST or None)
    question = None
    if request.method == "POST" and form.is_valid():
        try:
            question = answer_question(form.cleaned_data["question"])
        except OpenRouterError as exc:
            messages.error(request, f"LLM error: {exc}")

    return render(
        request,
        "manuals_app/ask.html",
        {"form": form, "question": question, "recent": Question.objects.all()[:10]},
    )
