from django import forms

from .models import Pedido


class CheckoutForm(forms.ModelForm):
    class Meta:
        model = Pedido
        fields = ["nombre", "telefono", "entrega", "direccion", "metodo_pago", "nota"]
        widgets = {
            "entrega": forms.RadioSelect,
            "metodo_pago": forms.RadioSelect,
            "nota": forms.TextInput(attrs={"placeholder": "Opcional"}),
        }
        labels = {"nota": "Nota para la tienda"}

    def clean(self):
        datos = super().clean()
        if datos.get("entrega") == "envio" and not datos.get("direccion"):
            self.add_error("direccion", "Escribe la dirección para el envío.")
        return datos


class ComprobanteForm(forms.ModelForm):
    class Meta:
        model = Pedido
        fields = ["comprobante"]
        labels = {"comprobante": "Foto del comprobante"}

    def clean_comprobante(self):
        archivo = self.cleaned_data.get("comprobante")
        if not archivo:
            raise forms.ValidationError("Elige la foto del comprobante.")
        if archivo.size > 5 * 1024 * 1024:
            raise forms.ValidationError("La foto pesa más de 5 MB. Envía una más liviana.")
        return archivo
