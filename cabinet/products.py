import io
import json
import uuid
from pathlib import Path
from functools import wraps

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_GET, require_http_methods
from PIL import Image,ImageOps
from pillow_heif import register_heif_opener

from .models import Category, Product, Photo, Order

register_heif_opener()
catalog = json.loads((Path(__file__).parent.parent/"dist/catalog.json").read_text())


def can_edit(user):
    return user.is_staff or user.groups.filter(name="Редакторы товаров").exists()


def editor(view):
    @wraps(view)
    @login_required
    def checked(request,*args,**kwargs):
        if not can_edit(request.user):
            raise Http404
        return view(request,*args,**kwargs)
    return checked


def listing(p):
    photos = list(p.gallery.all())
    urls = [f.url for f in photos] + ([p.photo] if p.photo else [])
    thumb = photos[0].thumb if photos else p.thumb
    return dict(id=p.slug,cat=p.cat_id,name=p.name,note=p.note,price=p.prices,model=p.model,thumb=thumb,
                photo=urls[0] if urls else "",photos=urls)


def with_photos(q):
    from django.db.models import Prefetch
    return q.prefetch_related(Prefetch("gallery",queryset=Photo.objects.only("id","cover","product_id")))


@require_GET
def public(request):
    manage = can_edit(request.user)
    items = []
    for p in with_photos(Product.objects.filter(visible=True, cat__visible=True).order_by("cat__position", "cat_id", "id")):
        data = listing(p)
        if manage:
            data["edit"] = f"/cabinet/products/{p.id}/"
        items.append(data)
    categories = Category.objects.filter(visible=True, pk__in={item["cat"] for item in items})
    result = {"contacts": catalog.get("contacts", []), "products": items,
              "categories": list(categories.values("id", "title", "emoji"))}
    if manage:
        result["manage_categories"] = "/cabinet/categories/"
    return JsonResponse(result)


@require_GET
def photo(request,pk,kind):
    field = {"full":"image","thumb":"small"}.get(kind)
    if not field:
        raise Http404
    item = get_object_or_404(Photo.objects.only(field,"product__visible","product__cat__visible")
                             .select_related("product__cat"),pk=pk)
    if not (item.product.visible and item.product.cat.visible) and not can_edit(request.user):
        raise Http404
    return HttpResponse(bytes(getattr(item,field)),content_type="image/webp")


class Details(forms.ModelForm):
    cat = forms.ModelChoiceField(label="Раздел", queryset=Category.objects.all(), empty_label="Выберите раздел")
    price = forms.IntegerField(label="Цена, ₽",min_value=1,max_value=9999999)
    large = forms.IntegerField(label="Цена размера L, ₽",min_value=1,max_value=9999999,required=False)
    class Meta:
        model = Product
        fields = ["name","cat","price","large","note","visible"]
        widgets = {"note":forms.Textarea(attrs={"rows":4,"placeholder":"Размеры, цвета, что входит в комплект"})}


def convert(file):
    if file.size > 12*1024**2:
        raise ValueError("Одно фото должно весить до 12 МБ.")
    try:
        with Image.open(file,formats=["JPEG","PNG","WEBP","HEIF"]) as im:
            if im.width*im.height > 26000000 or min(im.size)<90:
                raise ValueError()
            im.thumbnail((1800,1800))
            pic = ImageOps.exif_transpose(im).convert("RGBA" if "A" in im.getbands() else "RGB")
            pic.info.clear()
            large,small = io.BytesIO(),io.BytesIO()
            pic.save(large,"WEBP",quality=86)
            pic.thumbnail((540,540))
            pic.save(small,"WEBP",quality=83)
            return Photo(image=large.getvalue(),small=small.getvalue())
    except (OSError,ValueError,TypeError,SyntaxError,Image.DecompressionBombError) as error:
        raise ValueError("Не удалось открыть фото. Загрузите JPG, PNG, WebP или HEIC до 26 Мп.") from error


@editor
@require_GET
def products(request):
    items = with_photos(Product.objects.select_related("cat").order_by("-id"))
    return render(request,"products.html",{"items":[(p,listing(p)) for p in items],
                  "categories":Category.objects.all(),"active":request.GET.get("cat","")})


@editor
@require_http_methods(["GET","POST"])
def edit(request,pk=None):
    item = get_object_or_404(Product.objects.select_related("cat"),pk=pk) if pk else Product(slug=uuid.uuid4().hex)
    if not pk and request.GET.get("cat"):
        item.cat_id = request.GET["cat"]
    form = Details(request.POST if request.method=="POST" else None,instance=item)
    old = list(item.gallery.defer("image","small")) if pk else []
    if form.is_valid():
        files = request.FILES.getlist("images")
        remove = set(request.POST.getlist("remove"))
        kept = [p for p in old if str(p.pk) not in remove]
        try:
            if len(files)+len(kept)>8 or sum(f.size for f in files)>32*1024**2:
                raise ValueError("Можно оставить до 8 фото. За раз загрузите до 32 МБ.")
            if item.visible and not (files or kept or item.thumb):
                raise ValueError("Добавьте фото или сохраните товар скрытым.")
            photos = [convert(f) for f in files]
            with transaction.atomic():
                if not Category.objects.filter(pk=item.cat_id).exists():
                    raise ValueError("Раздел уже удалили. Выберите другой.")
                if pk and str(Product.objects.get(pk=pk).revision)!=request.POST.get("revision"):
                    raise ValueError("Карточку уже меняли. Обновите страницу перед сохранением.")
                item.revision += 1
                item.save()
                item.gallery.exclude(pk__in=[p.pk for p in kept]).delete()
                for new in photos:
                    new.product=item
                    new.save()
                all_pics = kept+photos
                chosen = request.POST.get("cover")
                if all_pics:
                    first = next((p for p in kept if str(p.pk)==chosen), None)
                    if chosen=="new" and photos:
                        first=photos[0]
                    item.gallery.update(cover=False)
                    item.gallery.filter(pk=(first or all_pics[0]).pk).update(cover=True)
            status = "Товар скрыт."
            if item.visible:
                status = "Товар виден покупателям." if item.cat.visible else "Раздел скрыт, покупатели пока не видят товар."
            messages.success(request,"Карточка сохранена. "+status)
            return redirect("/cabinet/products/")
        except ValueError as exc:
            form.add_error(None,str(exc))
    return render(request,"edit.html",{"item":item,"form":form,"old":old})


class ToyOrder(forms.ModelForm):
    count = forms.IntegerField(label="Количество",initial=1,min_value=1,max_value=999)
    class Meta:
        model = Order
        fields=["contact","count","note","token"]
        labels={"contact":"Телефон, почта или Telegram","note":"Комментарий"}
        widgets={"note":forms.Textarea(attrs={"rows":3}),"token":forms.HiddenInput()}


@login_required
@require_http_methods(["GET","POST"])
def toy(request,slug):
    p=get_object_or_404(Product,slug=slug,visible=True,cat__visible=True)
    form=ToyOrder(request.POST if request.method=="POST" else None,initial={"token":uuid.uuid4()})
    large=request.POST.get("size")=="large" and p.large
    if form.is_valid():
        if request.POST.get("revision")!=str(p.revision):
            form.add_error(None,"Карточка изменилась. Проверьте стоимость и подтвердите заказ ещё раз.")
        else:
            price=p.large if large else p.price
            size=(" · L" if large else " · S") if p.large else ""
            data=form.cleaned_data.copy()
            Order.objects.get_or_create(owner=request.user,token=data.pop("token"),
                defaults={**data,"title":p.name+size, "layout":{},"unit_price":price})
            messages.success(request,"Заказ принят. Мастер свяжется с вами для уточнения деталей.")
            return redirect("/cabinet/")
    return render(request,"toy.html",{"p":p,"form":form,"art":listing(p)})
