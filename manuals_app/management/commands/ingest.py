"""Ingest PDF manuals from the command line.

Examples:
    # ingest 2 PDFs from the sample folder (good for a quick demo)
    python manage.py ingest manuals --limit 2

    # ingest specific files
    python manage.py ingest manuals/GL2000UserManualAP25482.pdf

    # ingest an entire folder
    python manage.py ingest manuals

Processing is synchronous: each page is summarized via OpenRouter, so a large
batch costs money and takes time. Use --limit to keep demos cheap.
"""

from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand

from manuals_app.models import Document
from manuals_app.services.openrouter import OpenRouterError
from manuals_app.services.pipeline import process_document


class Command(BaseCommand):
    help = "Extract, summarize and index one or more PDF manuals."

    def add_arguments(self, parser):
        parser.add_argument(
            "paths",
            nargs="*",
            default=["manuals"],
            help="PDF files or directories of PDFs (default: manuals/)",
        )
        parser.add_argument(
            "--limit", type=int, default=0, help="Max number of PDFs to ingest (0 = all)"
        )
        parser.add_argument(
            "--skip-existing",
            action="store_true",
            help="Skip PDFs whose title already has a ready Document",
        )

    def handle(self, *args, **options):
        pdfs = _collect(options["paths"])
        if not pdfs:
            self.stderr.write(self.style.WARNING("No PDF files found."))
            return
        if options["limit"]:
            pdfs = pdfs[: options["limit"]]

        self.stdout.write(f"Ingesting {len(pdfs)} PDF(s)...\n")
        ok = failed = skipped = 0

        for path in pdfs:
            title = path.stem
            if options["skip_existing"] and Document.objects.filter(
                title=title, status=Document.STATUS_READY
            ).exists():
                self.stdout.write(f"  skip  {title} (already ready)")
                skipped += 1
                continue

            document = Document(title=title)
            with path.open("rb") as fh:
                document.file.save(path.name, File(fh), save=True)

            self.stdout.write(f"  ...   {title}", ending="\r")
            try:
                process_document(document)
            except OpenRouterError as exc:
                self.stderr.write(self.style.ERROR(f"  FAIL  {title}: {exc}"))
                failed += 1
                continue
            except Exception as exc:  # noqa: BLE001
                self.stderr.write(self.style.ERROR(f"  FAIL  {title}: {exc}"))
                failed += 1
                continue

            self.stdout.write(
                self.style.SUCCESS(f"  ok    {title} ({document.pages.count()} pages)")
            )
            ok += 1

        self.stdout.write(
            f"\nDone. {ok} ingested, {skipped} skipped, {failed} failed."
        )


def _collect(paths) -> list[Path]:
    found: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            found.extend(sorted(p.glob("*.pdf")))
        elif p.suffix.lower() == ".pdf" and p.exists():
            found.append(p)
    return found
