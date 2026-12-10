# Pasos con Fe: tienda web

## Hecha con

- **Python** + Django (la web y el panel).
- **PostgreSQL** (la base de datos). Ya lo tienes instalado en tu PC.

## Preparar la base de datos (solo la primera vez)

En PowerShell:

```
cd c:\proyectos\tienda_zapatos
powershell -ExecutionPolicy Bypass -File .\crear_base_postgres.ps1
```

Te pide **una vez** la contraseña del usuario `postgres` (la que pusiste al instalar PostgreSQL).
El script crea la base `pasosconfe`, un usuario propio para la tienda, las tablas, pasa los productos de ejemplo
y comprueba que todo funcione. La conexión queda guardada en el archivo `.env`: **no lo compartas**.

## Abrir la tienda en tu PC

En PowerShell, una línea a la vez:

```
cd c:\proyectos\tienda_zapatos
.\venv\Scripts\python manage.py runserver
```

Luego abre en el navegador: http://127.0.0.1:8000

Para apagarla: Ctrl + C en PowerShell.

## Crear tu usuario del panel (solo la primera vez)

```
cd c:\proyectos\tienda_zapatos
.\venv\Scripts\python manage.py createsuperuser
```

Te pide usuario, correo (puedes dejarlo vacío) y contraseña. La contraseña no se ve mientras escribes: es normal.

Panel: http://127.0.0.1:8000/admin/

## Qué hacer en el panel

1. **Configuración de la tienda**: revisa WhatsApp, dirección y horario, y sube la foto del **QR de pago** de tu banco.
   - En "Portada de la web" cambias el aviso de la barra de arriba, el título grande, la **foto de la portada**
     (horizontal, ideal 1600 × 600) y el **catálogo en PDF** (si lo subes, aparece el botón "Descargar catálogo PDF").
2. **Categorías**: las que salen en el menú de la izquierda y en los botones de arriba del catálogo. El "orden" decide cuál va primero.
3. **Marcas**: puedes subir el **logo** de cada una para la franja de marcas. Si no hay logo, se muestra el nombre.
4. **Productos**: borra los de ejemplo y agrega los tuyos con foto, precio y el stock de cada talla.
   - Fotos: mejor con **fondo blanco** y el zapato de costado, como en un catálogo.
   - "Precio ($)" es opcional: si lo llenas, se ve "$75.00 / Bs. 520".
   - "Etiqueta" pone la cinta de color: Nuevo (verde), Best Seller (naranja) u Oferta (roja).
     Los que tienen "Nuevo" son los que salen en **Novedades**.
   - "Sello" es la cinta oscura ("100% Cuero Brasil"). Déjalo vacío para quitarla.
   - "Mostrar en inicio" pone el zapato en "Nuestros destacados".
   - "Visible en la web" lo oculta sin borrarlo.
5. **Consultas por WhatsApp**: cada vez que alguien toca "Pedir por WhatsApp", queda anotado qué modelo y qué talla
   preguntó. Así sabes qué zapatos piden más, aunque la venta se cierre por chat.
6. **Pedidos**: aquí llegan las compras. Abre uno para ver el comprobante.
   Con las acciones de arriba lo marcas como pagado, entregado o cancelado (cancelar devuelve el stock).

## Cómo compra un cliente

- **Por WhatsApp**: elige talla y toca "Pedir por WhatsApp" (te llega el modelo y la talla).
- **En la web**: carrito → "Hacer el pedido" → paga con QR y sube el comprobante, o elige pagar al recoger.
  El stock se descuenta al confirmar el pedido.

## Actualizar el stock desde tu Excel

Guarda tu Excel de inventario (con las hojas Inventario y Precio) en la carpeta `carga` y escribe:

```
cd c:\proyectos\tienda_zapatos
.\venv\Scripts\python manage.py importar_excel carga\T_CD.xlsx
```

- Los zapatos se reconocen por su código (IN01, IN02...): se actualiza el stock y el precio, sin duplicar.
- Los códigos nuevos se agregan con su foto. Los que no tienen precio entran ocultos.
- Lo que cambiaste en el panel (visible, etiqueta, sello, descripción, foto) se respeta.
- Para ver qué haría sin guardar nada, agrega `--probar` al final.

## Respaldos (hazlo cada semana)

```
cd c:\proyectos\tienda_zapatos
.\venv\Scripts\python manage.py respaldo
```

Crea un archivo `.zip` en la carpeta `respaldos` con todos los datos (productos, stock, pedidos, consultas)
y todas las fotos. Copia ese zip a un USB o a Google Drive. Cómo recuperarlo: está explicado al inicio de
`tienda/management/commands/respaldo.py`.

## Cómo está armada (para quien la publique en internet)

- Una sola base de datos para la web pública y para el panel `/admin/`: el stock que cambias en el panel
  se ve al instante en la web, y cada pedido web lo descuenta al confirmarse.
- Las fotos se guardan en la carpeta `media/` del servidor; en la base de datos solo va el nombre del archivo.
- La base de datos es PostgreSQL. En el hosting basta con definir las variables `POSTGRES_DB`,
  `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST` y `SECRET_KEY` (las mismas que hay en `.env`).
- El panel exige usuario y contraseña, y cada acción se revisa en el servidor, no solo en la pantalla.
  Usa una contraseña larga y no la compartas.

## Comprobar que todo funciona

```
.\venv\Scripts\python manage.py test tienda
```
