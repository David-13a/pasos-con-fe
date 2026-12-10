"""Guarda una copia de seguridad de la tienda: datos + fotos, en un solo .zip.

Uso:  python manage.py respaldo
Se guarda en la carpeta respaldos/. Cópiala a un USB o a Google Drive de vez en cuando.

Para recuperar un respaldo en una tienda nueva y vacía:
  1. Descomprime el .zip.
  2. Copia la carpeta media/ del zip al lado de manage.py.
  3. python manage.py migrate
  4. python manage.py loaddata datos.json
"""
import io
import zipfile
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Copia de seguridad de la base de datos y las fotos en respaldos/."

    def handle(self, *args, **opts):
        carpeta = Path(settings.BASE_DIR) / "respaldos"
        carpeta.mkdir(exist_ok=True)
        destino = carpeta / f"respaldo-{datetime.now():%Y-%m-%d-%H%M}.zip"

        datos = io.StringIO()
        # JSON: se puede cargar en cualquier PostgreSQL nuevo con loaddata.
        call_command("dumpdata", "tienda", "auth.user", indent=1, stdout=datos)

        media = Path(settings.MEDIA_ROOT)
        fotos = [f for f in media.rglob("*") if f.is_file()] if media.exists() else []
        with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("datos.json", datos.getvalue())
            for f in fotos:
                z.write(f, Path("media") / f.relative_to(media))

        self.stdout.write(self.style.SUCCESS(
            f"Respaldo listo: {destino} ({len(fotos)} archivo(s) de fotos)."))
