import shutil
import tempfile
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Categoria, ConsultaWhatsApp, Marca, Pedido, Producto, Talla

MEDIA = tempfile.mkdtemp()


def _png():
    import io

    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), "white").save(buf, "PNG")
    return buf.getvalue()


PNG = _png()


@override_settings(MEDIA_ROOT=MEDIA)
class FlujoCompraTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        marca = Marca.objects.create(nombre="Ferracini")
        self.otra_marca = Marca.objects.create(nombre="Sollu")
        self.formales, _ = Categoria.objects.get_or_create(nombre="Mocasines & Formales")
        self.casual, _ = Categoria.objects.get_or_create(nombre="Zapatillas / Casual")
        self.varon = Producto.objects.create(
            marca=marca, nombre="Oxford", genero="varon", categoria=self.formales, etiqueta="nuevo",
            color="Café", precio=Decimal("500"), destacado=True)
        Talla.objects.create(producto=self.varon, numero=40, stock=2)
        Talla.objects.create(producto=self.varon, numero=41, stock=0)
        self.mujer = Producto.objects.create(
            marca=self.otra_marca, nombre="Bailarina", genero="mujer", categoria=self.casual,
            precio=Decimal("250"))
        Talla.objects.create(producto=self.mujer, numero=36, stock=1)

    def test_paginas_publicas(self):
        for url in ["/", "/catalogo/", "/varon/", "/mujer/", "/novedades/", "/ofertas/", "/marcas/", "/contacto/",
                    self.varon.get_absolute_url(), "/carrito/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_filtro_por_genero_y_talla(self):
        r = self.client.get("/mujer/")
        self.assertContains(r, "Bailarina")
        self.assertNotContains(r, "Oxford")
        r = self.client.get("/catalogo/?talla=41")
        self.assertNotContains(r, "Oxford")  # la 41 está agotada
        r = self.client.get("/catalogo/?talla=40")
        self.assertContains(r, "Oxford")

    def test_filtros_del_menu_lateral(self):
        r = self.client.get(f"/catalogo/?categoria={self.casual.id}")
        self.assertContains(r, "Bailarina")
        self.assertNotContains(r, "Oxford")
        r = self.client.get(f"/catalogo/?marca={self.otra_marca.id}")
        self.assertContains(r, "Bailarina")
        self.assertNotContains(r, "Oxford")
        r = self.client.get("/catalogo/?min=300&max=600")
        self.assertContains(r, "Oxford")
        self.assertNotContains(r, "Bailarina")
        r = self.client.get("/catalogo/?talla=36&talla=40")  # varias tallas a la vez
        self.assertContains(r, "Oxford")
        self.assertContains(r, "Bailarina")
        r = self.client.get("/catalogo/?min=abc&marca=x")  # valores raros no rompen la página
        self.assertEqual(r.status_code, 200)

    def test_novedades_muestra_los_nuevos(self):
        r = self.client.get("/novedades/")
        self.assertContains(r, "Oxford")
        self.assertNotContains(r, "Bailarina")

    def test_ofertas(self):
        r = self.client.get("/ofertas/")
        self.assertContains(r, "no tenemos zapatos en oferta")
        self.mujer.precio_antes = Decimal("300")  # 300 -> 250
        self.mujer.save()
        self.assertEqual((self.mujer.en_oferta, self.mujer.descuento, self.mujer.ahorro), (True, 17, Decimal("50")))
        r = self.client.get("/ofertas/")
        self.assertContains(r, "Bailarina")
        self.assertContains(r, "-17%")
        self.assertContains(r, "<del>")
        self.assertNotContains(r, "Oxford")
        r = self.client.get(self.mujer.get_absolute_url())
        self.assertContains(r, "Ahorras Bs. 50")
        self.mujer.precio_antes = Decimal("200")  # "antes" más barato que ahora: no es oferta
        self.mujer.save()
        self.assertNotContains(self.client.get("/ofertas/"), "Bailarina")

    def test_whatsapp_guarda_la_consulta(self):
        r = self.client.get(self.varon.get_absolute_url())
        self.assertContains(r, f"/whatsapp/?producto={self.varon.id}")
        r = self.client.get(f"/whatsapp/?producto={self.varon.id}&talla=40")
        self.assertTrue(r["Location"].startswith("https://wa.me/59160272781?text="))
        self.assertIn("talla%2040", r["Location"])
        consulta = ConsultaWhatsApp.objects.get()
        self.assertEqual((consulta.producto, consulta.talla), (self.varon, 40))
        r = self.client.get("/whatsapp/")  # botón general, sin producto
        self.assertTrue(r["Location"].startswith("https://wa.me/"))
        self.assertEqual(ConsultaWhatsApp.objects.count(), 2)

    def test_carrito_respeta_stock(self):
        url = reverse("tienda:carrito_agregar", args=[self.varon.id])
        for _ in range(3):
            self.client.post(url, {"talla": 40})
        self.assertEqual(self.client.session["carrito"], {f"{self.varon.id}-40": 2})
        self.client.post(url, {"talla": 41})  # agotada
        self.assertNotIn(f"{self.varon.id}-41", self.client.session["carrito"])

    def test_compra_completa_con_qr(self):
        self.client.post(reverse("tienda:carrito_agregar", args=[self.varon.id]), {"talla": 40})
        self.client.post(reverse("tienda:carrito_agregar", args=[self.mujer.id]), {"talla": 36})
        r = self.client.post(reverse("tienda:checkout"), {
            "nombre": "Ana", "telefono": "70000000", "entrega": "tienda",
            "metodo_pago": "qr", "nota": "",
        })
        pedido = Pedido.objects.get()
        self.assertRedirects(r, pedido.get_absolute_url())
        self.assertEqual(pedido.total, Decimal("750"))
        self.assertEqual(Talla.objects.get(producto=self.varon, numero=40).stock, 1)
        self.assertEqual(Talla.objects.get(producto=self.mujer, numero=36).stock, 0)
        self.assertEqual(self.client.session["carrito"], {})

        r = self.client.post(pedido.get_absolute_url(), {
            "comprobante": SimpleUploadedFile("c.png", PNG, content_type="image/png")})
        pedido.refresh_from_db()
        self.assertEqual(pedido.estado, "verificar")
        self.assertTrue(pedido.comprobante)

    def test_envio_exige_direccion(self):
        self.client.post(reverse("tienda:carrito_agregar", args=[self.varon.id]), {"talla": 40})
        r = self.client.post(reverse("tienda:checkout"), {
            "nombre": "Ana", "telefono": "70000000", "entrega": "envio", "metodo_pago": "qr"})
        self.assertContains(r, "Escribe la dirección")
        self.assertFalse(Pedido.objects.exists())

    def test_cancelar_devuelve_stock(self):
        from django.contrib.auth.models import User
        self.client.post(reverse("tienda:carrito_agregar", args=[self.varon.id]), {"talla": 40})
        self.client.post(reverse("tienda:checkout"), {
            "nombre": "Ana", "telefono": "7", "entrega": "tienda", "metodo_pago": "tienda"})
        pedido = Pedido.objects.get()
        User.objects.create_superuser("admin", "", "clave-de-prueba-123")
        self.client.login(username="admin", password="clave-de-prueba-123")
        self.client.post("/admin/tienda/pedido/", {
            "action": "cancelar", "_selected_action": [pedido.pk]})
        pedido.refresh_from_db()
        self.assertEqual(pedido.estado, "cancelado")
        self.assertEqual(Talla.objects.get(producto=self.varon, numero=40).stock, 2)

    def test_panel_carga(self):
        from django.contrib.auth.models import User
        User.objects.create_superuser("admin", "", "clave-de-prueba-123")
        self.client.login(username="admin", password="clave-de-prueba-123")
        for url in ["/admin/tienda/producto/", "/admin/tienda/producto/add/",
                    f"/admin/tienda/producto/{self.varon.id}/change/", "/admin/tienda/pedido/",
                    "/admin/tienda/configuraciontienda/", "/admin/tienda/configuraciontienda/1/change/",
                    "/admin/tienda/categoria/", "/admin/tienda/marca/add/",
                    "/admin/tienda/consultawhatsapp/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
