import unicodedata
import uuid

from django import forms
from django.contrib import messages
from django.db import transaction
from django.db.models import Count, F, Max, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from .models import Category, Product
from .products import editor


class SectionForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["title", "emoji", "visible"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Например, Подарки", "autocomplete": "off"}),
            "emoji": forms.TextInput(attrs={"placeholder": "＋", "autocomplete": "off"}),
        }

    def clean_title(self):
        title = " ".join(self.cleaned_data["title"].split())
        if not title or any(c in title for c in "<>"):
            raise forms.ValidationError("Введите название без угловых скобок.")
        others = Category.objects.exclude(pk=self.instance.pk).values_list("title", flat=True)
        if any(t.casefold() == title.casefold() for t in others):
            raise forms.ValidationError("Такой раздел уже есть. Выберите другое название.")
        return title

    def clean_emoji(self):
        icon = self.cleaned_data["emoji"]
        if icon:
            parts = icon.split("\u200d")
            flag = len(icon) == 2 and all("🇦" <= c <= "🇿" for c in icon)
            if not flag and not all(part and unicodedata.category(part[0]) == "So"
                                    and all(unicodedata.category(c) in {"Sk", "Mn", "Me"} for c in part[1:])
                                    for part in parts):
                raise forms.ValidationError("Поставьте один эмодзи или оставьте поле пустым.")
        return icon


def section_list():
    return Category.objects.annotate(
        total=Count("products"), published=Count("products", filter=Q(products__visible=True))
    ).order_by("position", "id")


@editor
@require_http_methods(["GET", "POST"])
def manage(request, pk=None):
    if request.method == "POST":
        with transaction.atomic():
            return section_page(request, pk)
    if not pk and request.GET.get("choices"):
        return JsonResponse([{"id": c.pk, "title": str(c)} for c in Category.objects.all()], safe=False)
    return section_page(request, pk)


def section_page(request, pk):
    section = get_object_or_404(section_list(), pk=pk) if pk else None
    form = SectionForm(request.POST if request.method == "POST" else None, instance=section)
    # Отмеченные товары отправляем одним полем, чтобы не менять лимиты остальных форм.
    goods = Product.objects.exclude(cat_id=pk).select_related("cat").order_by("cat__position", "name")
    available = {f"{p.pk}:{p.revision}": p for p in goods}
    selected = set(filter(None, request.POST.get("move", "").split(",")))
    if form.is_valid():
        if section and str(section.revision) != request.POST.get("revision"):
            form.add_error(None, "Раздел уже меняли. Обновите страницу и проверьте правки.")
        elif not selected.issubset(available):
            form.add_error(None, "Список товаров изменился. Проверьте выбор и сохраните ещё раз.")
        else:
            obj = form.save(commit=False)
            if not pk:
                obj.pk = uuid.uuid4().hex
                last = Category.objects.aggregate(last=Max("position"))["last"]
                obj.position = 0 if last is None else last + 1
            obj.revision += 1
            obj.save()
            moved = Product.objects.filter(pk__in=[available[k].pk for k in selected]).update(
                cat=obj, revision=F("revision") + 1
            )
            result = f"Раздел «{obj.title}» " + ("сохранён." if pk else "добавлен.")
            if moved:
                result += f" Перенесено товаров — {moved}."
            if not obj.visible:
                result += " Раздел скрыт от покупателей."
            elif not obj.products.filter(visible=True).exists():
                result += " Чтобы раздел появился на витрине, добавьте хотя бы один видимый товар."
            messages.success(request, result)
            return redirect(reverse("categories") + "#content")

    return render(request, "categories.html", {
        "sections": section_list(), "section": section, "form": form,
        "goods": available.items(), "selected": selected.intersection(available),
        "icons": "🎁 ⭐ 🧸 🎨 🐾 🐉 🏡 🌿 🎄 🎉 🍰 🍓 🍕 🍟 🪄 🚀 🚗 🧩 💛 🛠️".split(),
    })


@editor
@require_POST
@transaction.atomic
def change(request, pk):
    current = get_object_or_404(Category, pk=pk)
    action = request.POST.get("action")
    if str(current.revision) != request.POST.get("revision"):
        messages.error(request, "Раздел уже меняли. Проверьте его и повторите действие.")
    elif action == "delete":
        if current.products.exists():
            messages.error(request, "Сначала перенесите все товары, включая скрытые, в другие разделы.")
        else:
            current.delete()
            messages.success(request, "Пустой раздел удалён.")
    elif action in ("up", "down"):
        if action == "up":
            other = Category.objects.filter(position__lt=current.position).last()
        else:
            other = Category.objects.filter(position__gt=current.position).first()
        if other:
            current.position, other.position = other.position, current.position
            Category.objects.bulk_update([current, other], ["position"])
        return redirect(reverse("categories") + "#section-" + pk)
    else:
        raise Http404
    return redirect("categories")
