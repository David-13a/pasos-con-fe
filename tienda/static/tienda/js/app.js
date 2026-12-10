// Pequeñas ayudas: la página funciona igual sin JavaScript.
document.documentElement.classList.add("con-js");

// En el celular, el filtro de marcas empieza cerrado (salvo que haya una marca elegida).
if (matchMedia("(max-width: 860px)").matches) {
  document.querySelectorAll("details[data-cerrar-en-celular]").forEach((d) => {
    if (!d.querySelector("input:checked")) d.open = false;
  });
}

// Filtros y cantidades: se aplican apenas cambias la opción.
document.querySelectorAll("form[data-autoenviar]").forEach((form) => {
  form.addEventListener("change", () => form.requestSubmit());
});
document.querySelectorAll("input[data-autoenviar]").forEach((input) => {
  input.addEventListener("change", () => input.form.requestSubmit());
});

// "Pedir por WhatsApp" lleva la talla elegida en el mensaje.
document.querySelectorAll("form.comprar").forEach((form) => {
  const enlace = form.querySelector("[data-enlace-whatsapp]");
  if (!enlace) return;
  const base = enlace.href;
  form.addEventListener("change", () => {
    const talla = form.querySelector('input[name="talla"]:checked');
    if (talla) enlace.href = base + "&talla=" + encodeURIComponent(talla.value);
  });
});

// Checkout: la dirección solo se pide si eligen envío a domicilio.
const campoDireccion = document.querySelector("[data-solo-envio]");
if (campoDireccion) {
  const actualizar = () => {
    const envio = document.querySelector('input[name="entrega"][value="envio"]');
    campoDireccion.hidden = !(envio && envio.checked);
  };
  document.querySelectorAll('input[name="entrega"]').forEach((r) => r.addEventListener("change", actualizar));
  if (!campoDireccion.classList.contains("campo--error")) actualizar();
}
