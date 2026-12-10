"""Carga o actualiza los zapatos desde el Excel de inventario de la tienda (T_CD.xlsx).

Uso:  python manage.py importar_excel carga\\T_CD.xlsx
      python manage.py importar_excel carga\\T_CD.xlsx --probar   (muestra qué haría, sin guardar)

Lee:
- Hoja "Inventario": código, nombre, marca, color y stock por talla (columnas 4..9 = 34..39, 0..3 = 40..43).
  Las fotos están pegadas en los comentarios de la columna FOTO.
- Hoja "Precio": precio en Bs por nombre + marca + color.
- Hoja "Principal" (opcional): tipo de zapato y ventas, para la categoría y los "Best Seller".

Se puede volver a ejecutar: actualiza por código (IN01, IN02...) y reemplaza el stock por el del Excel.
Lo que cambies a mano en el panel (visible, etiqueta, sello, descripción) se respeta al actualizar.
"""
import io
import re
import zipfile
from decimal import Decimal

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from openpyxl import load_workbook
from PIL import Image

from tienda.models import Categoria, Marca, Producto, Talla

# Columnas de tallas de la hoja Inventario (F..P) -> talla real
TALLAS = [33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43]
CANTIDAD_BEST_SELLER = 8
PALABRAS_MINUSCULA = {"de", "con", "en", "el", "la", "y", "del"}


def normal(texto):
    t = " ".join(str(texto or "").upper().split())
    return t.translate(str.maketrans("ÁÉÍÓÚ", "AEIOU"))


def bonito(texto):
    """'OXFORD CAMEL LISO' -> 'Oxford Camel Liso'."""
    palabras = " ".join(str(texto or "").replace("´", "'").split()).lower().split(" ")
    return " ".join(
        p if (i and p in PALABRAS_MINUSCULA) else p[:1].upper() + p[1:]
        for i, p in enumerate(palabras)
    )


def fotos_por_fila(ruta):
    """Fotos pegadas en comentarios: {número de fila: bytes de la imagen}."""
    z = zipfile.ZipFile(ruta)
    vml = next((n for n in z.namelist() if n.startswith("xl/drawings/vmlDrawing")), None)
    if not vml:
        return {}
    rels_nombre = vml.replace("drawings/", "drawings/_rels/") + ".rels"
    rels = dict(re.findall(r'Id="(rId\d+)"[^>]*Target="\.\./media/([^"]+)"', z.read(rels_nombre).decode()))
    fotos = {}
    for forma in re.findall(r"<v:shape .*?</v:shape>", z.read(vml).decode("utf-8", "replace"), re.S):
        img = re.search(r'o:relid="(rId\d+)"', forma)
        fila = re.search(r"<x:Row>(\d+)</x:Row>", forma)
        if img and fila and img.group(1) in rels:
            fotos[int(fila.group(1)) + 1] = z.read("xl/media/" + rels[img.group(1)])
    return fotos


def achicar(datos):
    """Las fotos del celular pesan mucho: se dejan en 1200 px de ancho máximo."""
    im = Image.open(io.BytesIO(datos))
    im = im.convert("RGB")
    im.thumbnail((1200, 1200))
    salida = io.BytesIO()
    im.save(salida, "JPEG", quality=85, optimize=True)
    return salida.getvalue()


def categoria_para(nombre, tipo, categorias):
    n = normal(nombre) + " " + normal(tipo)
    if re.search(r"\bBOT(A|IN)\b", n):
        return categorias["Botas"]
    if re.search(r"SPORT|TENIS|NIKE|ADIDAS|NEW BALANCE", n):
        return categorias["Zapatillas / Casual"]
    return categorias["Mocasines & Formales"]


def genero_para(nombre, tallas):
    n = normal(nombre)
    if "NINO" in n:
        return Producto.UNISEX
    if "MUJER" in n:
        return Producto.MUJER
    if "HOMBRE" in n:
        return Producto.VARON
    if tallas and max(tallas) <= 38:  # solo tallas chicas: modelo de mujer
        return Producto.MUJER
    return Producto.VARON


class Command(BaseCommand):
    help = "Carga o actualiza los zapatos desde el Excel de inventario."

    def add_arguments(self, parser):
        parser.add_argument("archivo")
        parser.add_argument("--probar", action="store_true", help="No guarda nada, solo muestra el resumen.")
        parser.add_argument("--borrar-ejemplos", action="store_true",
                            help="Borra los zapatos de ejemplo que trae la tienda.")

    def handle(self, archivo, probar=False, borrar_ejemplos=False, **opts):
        try:
            wb = load_workbook(archivo, data_only=True)
        except FileNotFoundError:
            raise CommandError(f"No encuentro el archivo {archivo}")
        if "Inventario" not in wb.sheetnames:
            raise CommandError("El Excel no tiene la hoja 'Inventario'.")

        clave = lambda n, m, c: (normal(n), normal(m), normal(c))
        precios = {}
        if "Precio" in wb.sheetnames:
            for r in wb["Precio"].iter_rows(min_row=2, values_only=True):
                if r[0] and isinstance(r[3], (int, float)):
                    precios[clave(r[0], r[1], r[2])] = Decimal(str(r[3]))
        principal = {}
        if "Principal" in wb.sheetnames:
            for r in wb["Principal"].iter_rows(min_row=2, values_only=True):
                if r[0]:
                    principal[clave(r[0], r[1], r[2])] = {
                        "tipo": r[19] or "", "ventas": r[15] if isinstance(r[15], (int, float)) else 0}
        fotos = fotos_por_fila(archivo)

        filas = []
        for n, r in enumerate(wb["Inventario"].iter_rows(min_row=2, values_only=True), start=2):
            codigo = str(r[0] or "").strip()
            if not re.match(r"^[A-Z]{1,4}\d+$", codigo, re.I):
                continue  # filas vacías o de totales
            stock = {t: int(v) for t, v in zip(TALLAS, r[5:16]) if isinstance(v, (int, float)) and v > 0}
            k = clave(r[1], r[3], r[4])
            extra = principal.get(k, {})
            filas.append({
                "codigo": codigo.upper(), "fila": n, "nombre": bonito(r[1]), "marca": bonito(r[3]),
                "color": bonito(r[4]), "stock": stock, "precio": precios.get(k),
                "tipo": extra.get("tipo", ""), "ventas": extra.get("ventas", 0), "foto": fotos.get(n),
            })

        # Best Seller: los más vendidos según la hoja Principal, que tengan precio y stock
        candidatos = sorted((f for f in filas if f["precio"] and f["stock"] and f["ventas"]),
                            key=lambda f: -f["ventas"])
        mejores = {f["codigo"] for f in candidatos[:CANTIDAD_BEST_SELLER]}

        con_precio = sum(1 for f in filas if f["precio"])
        self.stdout.write(
            f"Modelos: {len(filas)} | con precio (visibles): {con_precio} | "
            f"sin precio (ocultos): {len(filas) - con_precio} | "
            f"agotados: {sum(1 for f in filas if not f['stock'])} | con foto: {sum(1 for f in filas if f['foto'])}")
        if probar:
            for f in filas:
                self.stdout.write(f"  {f['codigo']:6} {f['marca']:12} {f['nombre'][:34]:34} {f['color']:9} "
                                  f"Bs {f['precio'] or '-':>5}  {f['stock']}")
            self.stdout.write(self.style.WARNING("Modo prueba: no se guardó nada."))
            return

        with transaction.atomic():
            if borrar_ejemplos:
                n, _ = Producto.objects.filter(codigo__isnull=True,
                                               descripcion__startswith="Modelo de ejemplo").delete()
                self.stdout.write(f"Zapatos de ejemplo borrados ({n} registros con sus tallas).")
            categorias = {c: Categoria.objects.get_or_create(nombre=c, defaults={"orden": i})[0]
                          for i, c in enumerate(["Mocasines & Formales", "Zapatillas / Casual", "Botas"])}
            nuevos = actualizados = 0
            for f in filas:
                marca, _ = Marca.objects.get_or_create(nombre=f["marca"])
                p = Producto.objects.filter(codigo=f["codigo"]).first()
                datos = dict(
                    nombre=f["nombre"], marca=marca, color=f["color"],
                    categoria=categoria_para(f["nombre"], f["tipo"], categorias),
                    genero=genero_para(f["nombre"], f["stock"]),
                )
                if p is None:
                    p = Producto(codigo=f["codigo"], sello="", precio=f["precio"] or 0,
                                 activo=bool(f["precio"]), **datos)
                    if f["codigo"] in mejores:
                        p.etiqueta, p.destacado = "best", True
                    nuevos += 1
                else:
                    for campo, valor in datos.items():
                        setattr(p, campo, valor)
                    if f["precio"]:
                        p.precio = f["precio"]
                    actualizados += 1
                if f["foto"] and not p.imagen:
                    p.imagen.save(f"{f['codigo'].lower()}.jpg", ContentFile(achicar(f["foto"])), save=False)
                p.save()
                p.tallas.all().delete()
                Talla.objects.bulk_create(Talla(producto=p, numero=t, stock=s) for t, s in f["stock"].items())
            vacias = Marca.objects.filter(productos__isnull=True).delete()[0]

        self.stdout.write(self.style.SUCCESS(
            f"Listo: {nuevos} zapatos nuevos, {actualizados} actualizados. "
            f"Marcas sin zapatos borradas: {vacias}."))
