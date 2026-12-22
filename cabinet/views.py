from django import forms
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Q
from django.http import Http404, HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from .layout import read_layout, preview
from .models import Order
from . import categories, generator, products


def private(get_response):
    def middleware(request):
        response = get_response(request)
        response["Cache-Control"] = "private, no-store"
        response["X-Robots-Tag"] = "noindex, nofollow"
        return response
    return middleware


class Purchase(forms.ModelForm):
    count = forms.IntegerField(min_value=1, max_value=999)
    class Meta:
        model = Order
        fields = ["contact", "count", "note", "token"]


class Progress(forms.ModelForm):
    class Meta:
        model = Order
        fields = ["stage", "message"]


@require_GET
def state(request):
    return JsonResponse({"signed": request.user.is_authenticated, "csrf": get_token(request)})


@require_http_methods(["GET","POST"])
def enter(request, signup=False):
    target = "/roller/?order=1" if request.GET.get("next") == "roller" else "/cabinet/"
    import re
    requested = request.GET.get("next","")
    if requested in ("/cabinet/products/", "/cabinet/categories/") or re.fullmatch(r"/cabinet/(?:[0-9]{1,18}/)?generator/", requested):
        target=requested
    if re.fullmatch(r"/cabinet/buy/[-a-zA-Z0-9_]+/",requested):
        target = requested
    if request.user.is_authenticated:
        return redirect(target)
    data = request.POST if request.method == "POST" else None
    form = UserCreationForm(data) if signup else AuthenticationForm(request, data)
    if form.is_valid():
        try:
            user = form.save() if signup else form.get_user()
        except IntegrityError:
            form.add_error("username", "Это имя уже занято.")
        else:
            login(request, user)
            return redirect(target)
    return render(request,"enter.html",{"form":form,"signup":signup,"editor":target.startswith("/roller"),"next":requested})


@require_POST
def leave(request):
    logout(request)
    return redirect("/cabinet/enter/")


@require_POST
@login_required
def buy(request):
    form = Purchase(request.POST)
    try:
        layout = read_layout(request.POST.get("art"))
    except (ValueError,TypeError,RecursionError):
        return JsonResponse({"error":"Не удалось проверить оттиск. Обновите макет и попробуйте ещё раз."},status=400)
    if not form.is_valid():
        return JsonResponse({"error":"Проверьте контакт, количество и комментарий."},status=400)
    title = " / ".join(t for t in (layout["line1"],layout["line2"]) if t)
    data = form.cleaned_data.copy()
    order, created = Order.objects.get_or_create(owner=request.user, token=data.pop("token"),
        defaults={"layout":layout, "title":title or "Оттиск со знаком", **data})
    if created:
        messages.success(request, f"Заказ №{order.pk} принят. Мастер свяжется с вами для уточнения стоимости и срока.")
    return JsonResponse({"id":order.pk})


def accessible(user):
    return Order.objects.all() if user.is_staff else Order.objects.filter(owner=user)


@require_GET
@login_required
def board(request):
    orders = accessible(request.user).select_related("owner").defer("layout","token")
    selected = request.GET.get("stage","")
    query = request.GET.get("q","").strip()[:90]
    if selected in Order.Stage.values:
        orders = orders.filter(stage=selected)
    if query:
        cond = Q(title__icontains=query) | Q(contact__icontains=query)
        if query.isdecimal() and len(query)<15:
            cond |= Q(id=int(query))
        orders = orders.filter(cond)
    page = Paginator(orders,12).get_page(request.GET.get("p"))
    return render(request,"board.html",{"edit_products":products.can_edit(request.user),"page":page,"q":query,"stages":Order.Stage.choices,"active":selected})


@require_GET
@login_required
def picture(request,pk):
    order = get_object_or_404(accessible(request.user),pk=pk)
    if not order.layout:
        raise Http404
    return HttpResponse(preview(order.layout),content_type="image/png")


@require_GET
@login_required
def export(request,pk):
    if not request.user.is_staff:
        raise Http404
    order = get_object_or_404(Order,pk=pk)
    if not order.layout:
        raise Http404
    response = JsonResponse({**order.layout,"order":order.pk})
    response["Content-Disposition"] = f'attachment; filename="order-{order.pk}.json"'
    return response


@require_POST
@login_required
def update(request,pk):
    if not request.user.is_staff:
        raise Http404
    order = get_object_or_404(Order,pk=pk)
    form = Progress(request.POST, instance=order)
    if form.is_valid():
        form.save()
        messages.success(request, f"Изменения заказа №{pk} видны клиенту.")
    else:
        messages.error(request, "Проверьте статус и текст сообщения.")
    return redirect(f"/cabinet/?q={pk}")


@login_required
@require_http_methods(["GET","POST"])
def password(request):
    form = PasswordChangeForm(request.user,request.POST if request.method=="POST" else None)
    if form.is_valid():
        update_session_auth_hash(request,form.save())
        messages.success(request,"Пароль изменён.")
        return redirect("/cabinet/")
    return render(request,"password.html",{"form":form})


urlpatterns = [
    path("cabinet/generator/", generator.page, name="generator"),
    path("cabinet/<int:pk>/generator/", generator.page, name="generate_order"),
    path("cabinet/generator/app.js", generator.script, {"worker": False}),
    path("cabinet/generator/worker.js", generator.script, {"worker": True}),
    path("cabinet/password/",password),
    path("cabinet/catalog/",products.public),
    path("cabinet/categories/", categories.manage, name="categories"),
    path("cabinet/categories/<slug:pk>/", categories.manage, name="edit_category"),
    path("cabinet/categories/<slug:pk>/change/", categories.change, name="change_category"),
    path("cabinet/photos/<int:pk>/<str:kind>.webp",products.photo),
    path("cabinet/products/",products.products),
    path("cabinet/products/new/",products.edit),
    path("cabinet/products/<int:pk>/",products.edit),
    path("cabinet/buy/<slug:slug>/",products.toy),
    path("cabinet/",board), path("cabinet/state/",state),
    path("cabinet/enter/",enter),path("cabinet/register/",enter,{"signup":True}),
    path("cabinet/leave/",leave),path("cabinet/order/",buy),
    path("cabinet/<int:pk>/preview.png",picture),path("cabinet/<int:pk>/file/",export),
    path("cabinet/<int:pk>/update/",update),
]
