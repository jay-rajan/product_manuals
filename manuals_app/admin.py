from django.contrib import admin

from .models import Document, Page, Question


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "created_at")
    list_filter = ("status",)


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    list_display = ("document", "page_number")


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("text", "selected_document", "created_at")
