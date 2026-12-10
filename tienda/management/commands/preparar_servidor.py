"""Se ejecuta en Render en cada publicación (ver build.sh).

1. Si la base está vacía, carga los productos, marcas, tallas y configuración
   de datos_iniciales.json (la copia que se hizo desde la base de tu computadora).
2. Si todavía no hay ningún administrador, crea uno con las variables
   ADMIN_USUARIO y ADMIN_CLAVE que escribiste en el panel de Render.
"""
import os
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand

from tienda.models import Producto


class Command(BaseCommand):
    help = "Carga los datos iniciales y crea el administrador (solo la primera vez)."

    def handle(self, *args, **opciones):
        archivo = Path(settings.BASE_DIR) / "datos_iniciales.json"
        if Producto.objects.exists():
            self.stdout.write("La base ya tiene productos: no se carga nada.")
        elif archivo.exists():
            call_command("loaddata", str(archivo))
            self.stdout.write(self.style.SUCCESS("Datos iniciales cargados."))
        else:
            self.stdout.write("No hay datos_iniciales.json: la tienda empieza vacía.")

        Usuario = get_user_model()
        usuario = os.environ.get("ADMIN_USUARIO", "").strip()
        clave = os.environ.get("ADMIN_CLAVE", "").strip()
        if Usuario.objects.filter(is_superuser=True).exists():
            self.stdout.write("Ya existe un administrador.")
        elif usuario and clave:
            Usuario.objects.create_superuser(usuario, "", clave)
            self.stdout.write(self.style.SUCCESS(f"Administrador «{usuario}» creado."))
        else:
            self.stdout.write("Falta ADMIN_USUARIO / ADMIN_CLAVE: no se creó administrador.")
