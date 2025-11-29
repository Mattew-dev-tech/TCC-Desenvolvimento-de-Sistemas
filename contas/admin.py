from django.contrib import admin
from .models import Roupa,Pedido,ItemPedido

# Register your models here.
admin.site.register(Roupa)
admin.site.register(Pedido)
admin.site.register(ItemPedido)