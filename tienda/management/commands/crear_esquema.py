"""Crea el esquema propio de la tienda (DB_ESQUEMA) si la base es compartida.

Se ejecuta en build.sh antes de migrate. Sin DB_ESQUEMA no hace nada.
"""
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = "Crea el esquema DB_ESQUEMA en la base si no existe."

    def handle(self, *args, **opciones):
        esquema = settings.DB_ESQUEMA
        if not esquema:
            self.stdout.write("Sin DB_ESQUEMA: se usa el esquema normal.")
            return
        if not esquema.isidentifier():
            raise SystemExit(f"DB_ESQUEMA inválido: {esquema!r}")
        with connection.cursor() as cursor:
            cursor.execute(f'CREATE SCHEMA IF NOT EXISTS "{esquema}"')
        self.stdout.write(self.style.SUCCESS(f"Esquema «{esquema}» listo."))
