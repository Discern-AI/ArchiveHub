"""Rebuild the world source catalogue from local clones of the two MIT catalogues."""

from pathlib import Path

from django.core.management.base import BaseCommand

from history.catalogue_import import main


class Command(BaseCommand):
    help = "Convert genealogy-mcp and genealogy-research source catalogues (ADR-057)."

    def add_arguments(self, parser):
        parser.add_argument("clones", help="Folder holding genealogy-mcp and genealogy-research")

    def handle(self, *args, clones, **options):
        n = main(Path(clones))
        self.stdout.write(f"{n} entries in sources_world.json. Review the diff before committing.")
