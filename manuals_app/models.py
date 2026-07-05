from django.db import models


class Document(models.Model):
    """An uploaded product manual PDF."""

    STATUS_PENDING = "pending"
    STATUS_PROCESSING = "processing"
    STATUS_READY = "ready"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_PROCESSING, "Processing"),
        (STATUS_READY, "Ready"),
        (STATUS_FAILED, "Failed"),
    ]

    title = models.CharField(max_length=300)
    file = models.FileField(upload_to="manuals/")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    summary = models.TextField(blank=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class Page(models.Model):
    """One page of a document: its extracted text and a short LLM summary."""

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="pages")
    page_number = models.PositiveIntegerField()
    text = models.TextField(blank=True)
    summary = models.TextField(blank=True)

    class Meta:
        ordering = ["page_number"]
        unique_together = ("document", "page_number")

    def __str__(self):
        return f"{self.document.title} — page {self.page_number}"


class Question(models.Model):
    """A question asked against the corpus, plus the answer we produced."""

    text = models.TextField()
    answer = models.TextField(blank=True)
    selected_document = models.ForeignKey(
        Document, on_delete=models.SET_NULL, null=True, blank=True, related_name="questions"
    )
    selected_pages = models.JSONField(default=list)  # e.g. [4, 5, 6]
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.text[:80]
