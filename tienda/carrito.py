"""Carrito guardado en la sesión del navegador: {"<producto_id>-<talla>": cantidad}."""
from decimal import Decimal

from .models import Producto, Talla

CLAVE = "carrito"


class Carrito:
    def __init__(self, request):
        self.session = request.session
        self.datos = self.session.get(CLAVE, {})

    def _guardar(self):
        self.session[CLAVE] = self.datos
        self.session.modified = True

    @staticmethod
    def _clave(producto_id, talla):
        return f"{producto_id}-{talla}"

    def stock(self, producto_id, talla):
        t = Talla.objects.filter(producto_id=producto_id, numero=talla).first()
        return t.stock if t else 0

    def agregar(self, producto_id, talla, cantidad=1):
        """Devuelve la cantidad que quedó en el carrito (limitada por el stock)."""
        clave = self._clave(producto_id, talla)
        nueva = min(self.datos.get(clave, 0) + cantidad, self.stock(producto_id, talla))
        if nueva > 0:
            self.datos[clave] = nueva
            self._guardar()
        return nueva

    def cambiar(self, clave, cantidad):
        if clave not in self.datos:
            return
        producto_id, talla = clave.split("-")
        cantidad = min(cantidad, self.stock(producto_id, talla))
        if cantidad > 0:
            self.datos[clave] = cantidad
        else:
            self.datos.pop(clave)
        self._guardar()

    def quitar(self, clave):
        self.datos.pop(clave, None)
        self._guardar()

    def vaciar(self):
        self.datos = {}
        self._guardar()

    def items(self):
        ids = {int(c.split("-")[0]) for c in self.datos}
        productos = Producto.objects.select_related("marca").in_bulk(ids)
        resultado = []
        for clave, cantidad in self.datos.items():
            pid, talla = (int(x) for x in clave.split("-"))
            producto = productos.get(pid)
            if not producto or not producto.activo:
                continue
            resultado.append({
                "clave": clave,
                "producto": producto,
                "talla": talla,
                "cantidad": cantidad,
                "subtotal": producto.precio * cantidad,
            })
        return resultado

    def total(self):
        return sum((i["subtotal"] for i in self.items()), Decimal("0"))

    def __len__(self):
        return sum(self.datos.values())
