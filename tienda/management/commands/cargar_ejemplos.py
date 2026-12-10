"""Carga marcas y zapatos de EJEMPLO para probar la tienda.

Uso:  python manage.py cargar_ejemplos
Los precios y modelos son inventados: cámbialos en /admin/ por los reales.
"""
from decimal import Decimal

from django.core.management.base import BaseCommand

from tienda.models import Categoria, Marca, Producto, Talla

MARCAS = ["Pegada", "Ferracini", "Sollu", "Democrata", "Guante", "Freezini",
          "Tarragona", "Sandder", "Federland"]

CATEGORIAS = ["Mocasines & Formales", "Zapatillas / Casual", "Botas", "Sandalias"]
F, C, B, S = CATEGORIAS

EJEMPLOS = [
    # marca, nombre, genero, categoria, color, precio, tallas, destacado, etiqueta
    ("Ferracini", "Oxford clásico", "varon", F, "Café", 520, range(38, 44), True, "best"),
    ("Democrata", "Derby liso", "varon", F, "Negro", 480, range(38, 44), True, "nuevo"),
    ("Pegada", "Mocasín de cuero", "varon", F, "Miel", 390, range(39, 43), True, "best"),
    ("Freezini", "Zapatilla urbana", "varon", C, "Blanco", 330, range(38, 44), True, "nuevo"),
    ("Tarragona", "Botín con cierre", "varon", B, "Café oscuro", 560, range(39, 44), False, ""),
    ("Sandder", "Casual con cordón", "varon", C, "Azul marino", 350, range(38, 43), False, ""),
    ("Sollu", "Bailarina acolchada", "mujer", C, "Nude", 260, range(34, 39), True, ""),
    ("Pegada", "Zapatilla de plataforma", "mujer", C, "Blanco", 340, range(34, 40), True, "nuevo"),
    ("Guante", "Taco bajo", "mujer", F, "Negro", 380, range(34, 39), True, ""),
    ("Federland", "Sandalia de tiras", "mujer", S, "Dorado", 240, range(35, 39), False, ""),
    ("Sollu", "Botín de tacón", "mujer", B, "Vino", 450, range(35, 40), True, "best"),
]


class Command(BaseCommand):
    help = "Carga marcas y zapatos de ejemplo."

    def handle(self, *args, **opts):
        for nombre in MARCAS:
            Marca.objects.get_or_create(nombre=nombre)
        for i, nombre in enumerate(CATEGORIAS):
            Categoria.objects.get_or_create(nombre=nombre, defaults={"orden": i})
        creados = 0
        for marca, nombre, genero, cat, color, precio, tallas, dest, etiqueta in EJEMPLOS:
            p, nuevo = Producto.objects.get_or_create(
                marca=Marca.objects.get(nombre=marca), nombre=nombre, color=color,
                defaults=dict(genero=genero, categoria=Categoria.objects.get(nombre=cat),
                              precio=Decimal(precio), destacado=dest, etiqueta=etiqueta,
                              descripcion="Modelo de ejemplo. Cambia este texto en el panel."),
            )
            if nuevo:
                creados += 1
                for i, n in enumerate(tallas):
                    # una talla agotada en cada modelo, para ver cómo se muestra
                    Talla.objects.create(producto=p, numero=n, stock=0 if i == 2 else 3)
        self.stdout.write(self.style.SUCCESS(f"Listo: {creados} zapatos de ejemplo cargados."))
