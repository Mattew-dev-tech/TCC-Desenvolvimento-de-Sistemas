from decimal import Decimal
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.utils.crypto import get_random_string
from django.contrib.auth.hashers import make_password
from django.contrib import messages
from django.contrib.auth.views import PasswordResetView
from django.urls import reverse_lazy
from django.template.loader import render_to_string
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.views import PasswordResetConfirmView, PasswordResetCompleteView
from django.shortcuts import get_object_or_404, redirect
from .models import Roupa
from .forms import RoupaForm
from .forms import PedidoForm
from .forms import ItemPedidoFormSet
from .models import Pedido, ItemPedido

@login_required
def dashboard(request):
    return render(request, 'loja/dashboard.html')

@login_required
def fazer_pedido(request):
    # Cria o carrinho na sessão se ainda não existir
    if 'carrinho' not in request.session:
        request.session['carrinho'] = []

    carrinho = request.session['carrinho']
    roupas = Roupa.objects.all()

    # Calcula o total do carrinho
    total = sum(Decimal(item['preco']) * item['quantidade'] for item in carrinho)

    if request.method == 'POST':
        if 'adicionar' in request.POST:
            roupa_id = request.POST.get('roupa')
            quantidade = int(request.POST.get('quantidade', 1))

            if roupa_id:
                roupa = Roupa.objects.get(id=roupa_id)

                # Verifica se já existe no carrinho
                for item in carrinho:
                    if item['id'] == roupa.id:
                        item['quantidade'] += quantidade
                        break
                else:
                    item = {
                        'id': roupa.id,
                        'nome': roupa.nome,
                        'preco': str(roupa.preco),
                        'quantidade': quantidade,
                        'imagem': roupa.imagem.url if roupa.imagem else None,
                    }
                    carrinho.append(item)

                request.session['carrinho'] = carrinho
                messages.success(request, f"✅ {roupa.nome} adicionado ao carrinho!")
                return redirect('fazer_pedido')

        if 'remover' in request.POST:
            roupa_id = int(request.POST.get('remover'))
            carrinho = [item for item in carrinho if item['id'] != roupa_id]
            request.session['carrinho'] = carrinho
            return redirect('fazer_pedido')

        if 'menos' in request.POST:
            roupa_id = int(request.POST.get('menos'))
            for item in carrinho:
                if item['id'] == roupa_id:
                    if item['quantidade'] > 1:
                        item['quantidade'] -= 1
                    else:
                        carrinho.remove(item)
                    break
            request.session['carrinho'] = carrinho
            return redirect('fazer_pedido')

        if 'mais' in request.POST:
            roupa_id = int(request.POST.get('mais'))
            for item in carrinho:
                if item['id'] == roupa_id:
                    item['quantidade'] += 1
                    break
            request.session['carrinho'] = carrinho
            return redirect('fazer_pedido')

        if 'limpar' in request.POST:
            request.session['carrinho'] = []
            return redirect('fazer_pedido')

        if 'confirmar' in request.POST:
            if carrinho:

        # Criar o pedido
                pedido = Pedido.objects.create(
            usuario=request.user,
            total=total,
            status='PENDENTE'
        )

        # Criar os itens do pedido
        for item in carrinho:
            ItemPedido.objects.create(
                pedido=pedido,
                roupa_id=item['id'],
                quantidade=item['quantidade'],
                valorUnitario=item['preco']
            )

        # Limpar o carrinho
        request.session['carrinho'] = []

        messages.success(request, "✅ Pedido realizado com sucesso!")
        return redirect('ver_pedidos')


    context = {
        'roupas': roupas,
        'carrinho': carrinho,
        'total': total,
    }
    return render(request, 'contas/fazer_pedido.html', context)

def limpar_carrinho(request):
    request.session['carrinho'] = []
    return redirect('fazer_pedido')

@login_required
def editar_roupa_view(request, id):
    if request.user.is_superuser:
        roupa = get_object_or_404(Roupa, id=id)  # admin pode editar qualquer roupa
    else:
        roupa = get_object_or_404(Roupa, id=id, usuario=request.user)  # usuário comum só a sua

    if request.method == 'POST':
        form = RoupaForm(request.POST, request.FILES, instance=roupa)
        if form.is_valid():
            form.save()
            return redirect('ver_roupas')
    else:
        form = RoupaForm(instance=roupa)

    return render(request, 'contas/editar_roupa.html', {
        'form': form,
        'roupa': roupa
    })

@login_required
def excluir_roupa_view(request, id):
    if request.user.is_superuser:  # admin pode excluir qualquer roupa
        roupa = get_object_or_404(Roupa, id=id)
    else:  # usuários comuns só podem excluir suas próprias roupas
        roupa = get_object_or_404(Roupa, id=id, usuario=request.user)

    roupa.delete()
    return redirect('ver_roupas')

@login_required
def cadastrar_pedido(request):
    if request.method == 'POST':
        form = PedidoForm(request.POST)
        if form.is_valid():
            pedido = form.save(commit=False)
            pedido.usuario = request.user
            pedido.save()
            return redirect('ver_pedidos')
    else:
        form = PedidoForm()
    return render(request, 'contas/cadastro_pedido.html', {'form': form})

@login_required
def lista_pedidos(request):
    pedidos = Pedido.objects.filter(usuario=request.user)
    return render(request, 'lista_pedidos.html', {'pedidos': pedidos})

@login_required
def excluir_pedido(request, pedido_id):
    # Admin pode excluir qualquer pedido
    if request.user.is_superuser:
        pedido = get_object_or_404(Pedido, id=pedido_id)
    else:
        # Usuário normal só pode excluir seus próprios pedidos
        pedido = get_object_or_404(Pedido, id=pedido_id, usuario=request.user)
    
    if request.method == "POST":
        pedido.delete()
        messages.success(request, "✅ Pedido excluído com sucesso!")
        return redirect('ver_pedidos')
    
    messages.error(request, "❌ Não foi possível excluir o pedido.")
    return redirect('ver_pedidos')

@login_required
def confirmar_pedido(request, pedido_id):
    if request.user.is_superuser:
        pedido = get_object_or_404(Pedido, id=pedido_id)
    else:
        pedido = get_object_or_404(Pedido, id=pedido_id, usuario=request.user)

    if pedido.status == 'PENDENTE':
        pedido.status = 'CONCLUIDO'
        pedido.save()
        messages.success(request, f"✅ Pedido #{pedido.id} confirmado com sucesso!")
    else:
        messages.warning(request, f"⚠️ O pedido #{pedido.id} já está {pedido.status.lower()}.")

    return redirect('ver_pedidos')

@login_required
def cancelar_pedido(request, pedido_id):
    if request.user.is_superuser:
        pedido = get_object_or_404(Pedido, id=pedido_id)
    else:
        pedido = get_object_or_404(Pedido, id=pedido_id, usuario=request.user)

    if pedido.status == 'PENDENTE':
        pedido.status = 'CANCELADO'
        pedido.save()
        messages.error(request, f"❌ Pedido #{pedido.id} foi cancelado.")
    else:
        messages.warning(request, f"⚠️ O pedido #{pedido.id} não pode ser cancelado, pois já está {pedido.status.lower()}.")

    return redirect('ver_pedidos')

class MinhaPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = 'contas/password_reset_confirm.html'
    success_url = reverse_lazy('senha_redefinida')

class MinhaPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = 'contas/password_reset_complete.html'

class MinhaPasswordResetView(PasswordResetView):
    template_name = 'contas/esqueceu_senha.html'
    email_template_name = 'contas/email_reset.html'
    success_url = reverse_lazy('email_enviado')

def redefinir_senha(request, uidb64, token):
    if request.method == 'POST':
        nova_senha = request.POST.get('nova_senha')
        confirmar_senha = request.POST.get('confirmar_senha')

        if nova_senha != confirmar_senha:
            messages.error(request, 'As senhas não coincidem.')
            return render(request, 'contas/redefinir_senha.html')

        user_id = request.session.get('user_id')
        if user_id:
            try:
                user = User.objects.get(id=user_id)
                user.password = make_password(nova_senha)
                user.save()
                return redirect('senha_alterada')
            except User.DoesNotExist:
                messages.error(request, 'Usuário não encontrado.')
        else:
            messages.error(request, 'Token inválido ou expirado.')

    return render(request, 'contas/redefinir_senha.html')

def esqueceu_senha(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        try:
            user = User.objects.get(email=email)
            token = get_random_string(20)
            link = f"http://127.0.0.1:8000/redefinir-senha/{token}"

            send_mail(
                'Recuperação de senha',
                f'Olá, clique no link para redefinir sua senha: {link}',
                'seuemail@gmail.com',
                [email],
                fail_silently=False,
            )
        except User.DoesNotExist:
            pass

        return redirect('email_enviado')

    return render(request, 'contas/esqueceu_senha.html')

@login_required(login_url='login')
def painel_view(request):
    return render(request, 'contas/painel.html', {'usuario': request.user})

@login_required
def cadastrar_roupa(request):
    if request.method == 'POST':
        form = RoupaForm(request.POST, request.FILES)
        if form.is_valid():
            roupa = form.save(commit=False)
            roupa.usuario = request.user
            roupa.save()
            return redirect('ver_roupas')
    else:
        form = RoupaForm()
    return render(request, 'contas/cadastro_roupa.html', {'form': form})

@login_required
def ver_roupas_view(request):
    roupas = Roupa.objects.all()
    return render(request, 'contas/ver_roupas.html', {'roupas': roupas})

@login_required
def ver_pedidos(request):
    if request.user.is_superuser:
        pedidos = Pedido.objects.all()
    else:
        pedidos = Pedido.objects.filter(usuario=request.user)
    return render(request, 'contas/ver_pedidos.html', {'pedidos': pedidos})

def logout_view(request):
    logout(request)
    return redirect('login')

def login_view(request):
    if request.user.is_authenticated:
        return redirect('painel')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('painel')  
        else:
            messages.error(request, 'Usuário ou senha incorretos.')
    
    return render(request, 'contas/login.html')

def cadastro_view(request):
    if request.user.is_authenticated:
        return redirect('painel')

    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        password2 = request.POST.get('password2')

        if password != password2:
            messages.error(request, 'As senhas não coincidem.')
        elif User.objects.filter(username=username).exists():
            messages.error(request, 'Esse nome de usuário já existe.')
        elif User.objects.filter(email=email).exists():
            messages.error(request, 'Esse e-mail já está em uso.')
        else:
            user = User.objects.create_user(username=username, email=email, password=password)
            user.save()
            messages.success(request, 'Cadastro realizado com sucesso! Faça o login.')
            return redirect('login')

    return render(request, 'contas/cadastro.html')

def email_enviado(request):
    return render(request, 'contas/email_enviado.html')

def senha_alterada(request):
    return render(request, 'contas/senha_alterada.html')

def home(request):
    return render(request, 'home.html')