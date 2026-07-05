from django import forms

from .models import Document


class UploadForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ["title", "file"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Optional — defaults to the filename"}),
        }

    # Title is optional in the UI; we fill it from the filename if blank.
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["title"].required = False

    def clean_file(self):
        f = self.cleaned_data["file"]
        if not f.name.lower().endswith(".pdf"):
            raise forms.ValidationError("Please upload a PDF file.")
        return f

    def save(self, commit=True):
        doc = super().save(commit=False)
        if not doc.title:
            doc.title = self.cleaned_data["file"].name.rsplit(".", 1)[0]
        if commit:
            doc.save()
        return doc


class AskForm(forms.Form):
    question = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Ask something about your manuals…"})
    )
