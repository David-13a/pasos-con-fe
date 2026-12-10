import secrets
from urllib.parse import quote

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify


class ConfiguracionTienda(models.Model):
    """Una sola fila: datos que el dueño puede cambiar sin tocar el código."""

    whatsapp = models.CharField(
        "WhatsApp", max_length=20, default=settings.TIENDA_WHATSAPP,
        help_text="Con código de país, sin + ni espacios. Ej: 59160272781",
    )
    direccion = models.CharField(
        "Dirección", max_length=200,
        default="Calle Uyustus, entre Calatayud y Munaypata, La Paz",
    )
    horario = models.CharField(
        "Horario", max_length=120, default="Lunes a sábado, 9:00 a 19:30",
    )
    qr_pago = models.ImageField(
        "QR de pago", upload_to="config/", blank=True,
        help_text="Imagen del QR de tu banco para recibir pagos.",
    )
    aviso_superior = models.CharField(
        "Aviso de la barra superior", max_length=120, blank=True,
        default="Envíos a todo el país | Zapatos 100% brasileños de calidad",
    )
    portada_titulo = models.CharField(
        "Título de la portada", max_length=80, default="Nueva colección de calzado brasileño",
    )
    portada_bajada = models.CharField(
        "Frase de la portada", max_length=120, default="Estilo, comodidad y calidad en cada paso",
    )
    portada_foto = models.ImageField(
        "Foto de la portada", upload_to="config/", blank=True,
        help_text="Foto horizontal grande (ideal 1600 × 600). Se muestra a la derecha de la portada.",
    )
    catalogo_pdf = models.FileField(
        "Catálogo en PDF", upload_to="config/", blank=True,
        help_text="Si subes un PDF, aparece el botón «Descargar catálogo PDF».",
    )
    instrucciones_pago = models.TextField(
        "Instrucciones de pago", blank=True,
        default="Escanea el QR con la app de tu banco, paga el total exacto "
        "y sube aquí la foto del comprobante.",
    )

    class Meta:
        verbose_name = "Configuración de la tienda"
        verbose_name_plural = "Configuración de la tienda"

    def __str__(self):
        return "Configuración de la tienda"

    @classmethod
    def actual(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    @property
    def whatsapp_local(self):
        """El número sin el código de país 591, para mostrarlo."""
        return self.whatsapp[3:] if self.whatsapp.startswith("591") else self.whatsapp

    def enlace_whatsapp(self, texto):
        return f"https://wa.me/{self.whatsapp}?text={quote(texto)}"


class Marca(models.Model):
    nombre = models.CharField(max_length=60, unique=True)
    logo = models.ImageField(
        upload_to="marcas/", blank=True,
        help_text="Opcional. Si no subes logo, se muestra el nombre.",
    )

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Categoria(models.Model):
    nombre = models.CharField(max_length=60, unique=True)
    orden = models.PositiveSmallIntegerField(
        default=0, help_text="Las de número más bajo salen primero.")

    class Meta:
        ordering = ["orden", "nombre"]
        verbose_name = "categoría"
        verbose_name_plural = "categorías"

    def __str__(self):
        return self.nombre


class Producto(models.Model):
    VARON, MUJER, UNISEX = "varon", "mujer", "unisex"
    GENEROS = [(VARON, "Varón"), (MUJER, "Mujer"), (UNISEX, "Unisex")]
    ETIQUETAS = [("", "Ninguna"), ("nuevo", "Nuevo"), ("best", "Best Seller"),
                 ("oferta", "Oferta")]

    codigo = models.CharField(
        "Código", max_length=20, unique=True, null=True, blank=True,
        help_text="Tu código de inventario (IN01, IN02...). Sirve para actualizar desde el Excel.")
    nombre = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    marca = models.ForeignKey(Marca, on_delete=models.PROTECT, related_name="productos")
    genero = models.CharField("Para", max_length=10, choices=GENEROS)
    categoria = models.ForeignKey(
        Categoria, on_delete=models.PROTECT, related_name="productos", verbose_name="Categoría")
    color = models.CharField(max_length=40, blank=True)
    precio = models.DecimalField("Precio (Bs)", max_digits=8, decimal_places=2)
    precio_antes = models.DecimalField(
        "Precio antes (Bs)", max_digits=8, decimal_places=2, null=True, blank=True,
        help_text="Para poner en oferta: el precio normal, sin descuento. Si es mayor que el "
                  "precio, el zapato sale en Ofertas con este precio tachado.")
    precio_usd = models.DecimalField(
        "Precio ($)", max_digits=8, decimal_places=2, null=True, blank=True,
        help_text="Opcional. Si lo llenas, se muestra «$75.00 / Bs. 520».")
    etiqueta = models.CharField(
        max_length=10, choices=ETIQUETAS, blank=True,
        help_text="Cinta de color en la esquina de la foto.")
    sello = models.CharField(
        max_length=30, blank=True, default="100% Cuero Brasil",
        help_text="Sello oscuro en la esquina de la foto. Déjalo vacío para no mostrarlo.")
    descripcion = models.TextField("Descripción", blank=True)
    imagen = models.ImageField(upload_to="productos/", blank=True)
    destacado = models.BooleanField("Mostrar en inicio", default=False)
    activo = models.BooleanField("Visible en la web", default=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado"]

    def __str__(self):
        return f"{self.marca} {self.nombre}"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(f"{self.marca.nombre} {self.nombre} {self.color}")[:120] or "zapato"
            slug, n = base, 2
            while Producto.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("tienda:producto", args=[self.slug])

    def tallas_disponibles(self):
        return [t for t in self.tallas.all() if t.stock > 0]

    @property
    def en_oferta(self):
        return bool(self.precio_antes and self.precio_antes > self.precio)

    @property
    def ahorro(self):
        return self.precio_antes - self.precio if self.en_oferta else 0

    @property
    def descuento(self):
        """Porcentaje de descuento redondeado: 520 -> 416 da 20."""
        if not self.en_oferta:
            return 0
        return round((1 - self.precio / self.precio_antes) * 100)

    @property
    def agotado(self):
        return not any(t.stock > 0 for t in self.tallas.all())


class Talla(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name="tallas")
    numero = models.PositiveSmallIntegerField("Talla")
    stock = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["numero"]
        unique_together = ["producto", "numero"]

    def __str__(self):
        return str(self.numero)


class Pedido(models.Model):
    ENTREGAS = [("tienda", "Recojo en tienda"), ("envio", "Envío a domicilio")]
    PAGOS = [
        ("qr", "Pago con QR (en línea)"),
        ("tienda", "Pago al recoger en tienda"),
    ]
    ESTADOS = [
        ("nuevo", "Nuevo"),
        ("verificar", "Comprobante por revisar"),
        ("pagado", "Pagado"),
        ("entregado", "Entregado"),
        ("cancelado", "Cancelado"),
    ]

    codigo = models.CharField(max_length=12, unique=True, editable=False)
    nombre = models.CharField("Nombre", max_length=100)
    telefono = models.CharField("Celular", max_length=20)
    entrega = models.CharField(max_length=10, choices=ENTREGAS, default="tienda")
    direccion = models.CharField("Dirección de envío", max_length=200, blank=True)
    metodo_pago = models.CharField("Pago", max_length=10, choices=PAGOS, default="qr")
    comprobante = models.ImageField(upload_to="comprobantes/", blank=True)
    nota = models.CharField(max_length=200, blank=True)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    estado = models.CharField(max_length=12, choices=ESTADOS, default="nuevo")
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado"]

    def __str__(self):
        return f"Pedido {self.codigo}"

    def save(self, *args, **kwargs):
        if not self.codigo:
            self.codigo = "PF" + secrets.token_hex(3).upper()
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("tienda:pedido", args=[self.codigo])

    def texto_whatsapp(self):
        lineas = [f"Hola, hice el pedido {self.codigo} en la web:"]
        for i in self.items.all():
            lineas.append(f"- {i.cantidad} x {i.descripcion} talla {i.talla}")
        lineas.append(f"Total: Bs {self.total:.2f}")
        lineas.append(f"Nombre: {self.nombre}")
        return "\n".join(lineas)


class ItemPedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="items")
    producto = models.ForeignKey(Producto, on_delete=models.SET_NULL, null=True)
    descripcion = models.CharField(max_length=180)
    talla = models.PositiveSmallIntegerField()
    cantidad = models.PositiveIntegerField(default=1)
    precio = models.DecimalField(max_digits=8, decimal_places=2)

    @property
    def subtotal(self):
        return self.precio * self.cantidad

    def __str__(self):
        return f"{self.cantidad} x {self.descripcion} ({self.talla})"


class ConsultaWhatsApp(models.Model):
    """Cada vez que alguien toca «Pedir por WhatsApp» en la web."""

    producto = models.ForeignKey(
        Producto, on_delete=models.SET_NULL, null=True, blank=True, related_name="consultas")
    talla = models.PositiveSmallIntegerField(null=True, blank=True)
    creado = models.DateTimeField("Fecha", auto_now_add=True)

    class Meta:
        ordering = ["-creado"]
        verbose_name = "consulta por WhatsApp"
        verbose_name_plural = "consultas por WhatsApp"

    def __str__(self):
        return f"{self.producto or 'Consulta general'}" + (f" talla {self.talla}" if self.talla else "")

    def texto(self):
        if not self.producto:
            return "Hola Pasos con Fe, quiero consultar por un modelo."
        p = self.producto
        texto = f"Hola, me interesa {p}{f' ({p.color})' if p.color else ''} de Bs {p.precio:.2f}."
        if self.talla:
            return texto + f" ¿Tienen talla {self.talla}?"
        return texto + " ¿Qué tallas tienen?"
