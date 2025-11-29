from django import template

register = template.Library()

@register.filter
def multiply(value, arg):
    """Multiplica dois valores no template."""
    try:
        return float(value) * float(arg)
    except:
        return 0


@register.filter
def moeda(valor):
    """Formata valor em moeda brasileira."""
    try:
        valor = float(valor)
        return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except:
        return "R$ 0,00"
