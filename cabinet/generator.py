"""Подготовка сменных колёс в браузере владельца."""
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from .models import Order


def require_master(user):
    if not user.is_authenticated or not user.is_active or not user.is_staff:
        raise Http404


@require_GET
@login_required
def page(request, pk=None):
    require_master(request.user)
    mask = None
    if pk is not None:
        order = get_object_or_404(Order.objects.only("layout"), pk=pk)
        if not order.layout or not order.layout.get("mask"):
            raise Http404
        mask = order.layout["mask"]
    try:
        licenses = (settings.GENERATOR_DIR / "LICENSES.txt").read_text(encoding="utf-8")
        if not (settings.GENERATOR_DIR / "worker.js").is_file():
            raise FileNotFoundError
    except OSError:
        licenses = None
    response = render(request, "generator.html", {
        "order_id": pk, "mask": mask, "licenses": licenses,
    }, status=200 if licenses else 503)
    response["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; worker-src 'self'; "
        "style-src 'self' 'unsafe-inline'; object-src 'none'; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    )
    return response


@require_GET
def script(request, worker):
    # Только два фиксированных пути вне dist. Проверка повторяется при каждой сборке.
    require_master(request.user)
    source = settings.GENERATOR_DIR / "worker.js" if worker else settings.BASE / "generator.js"
    try:
        stream = source.open("rb")
    except OSError:
        return HttpResponse(status=503)
    response = FileResponse(stream, content_type="text/javascript; charset=utf-8")
    response["Cross-Origin-Resource-Policy"] = "same-origin"
    if worker:
        # Embind создаёт обёртки через Function. Разрешаем их лишь в изолированном
        # вычислителе без сетевого доступа и внешних скриптов, не на самой странице.
        response["Content-Security-Policy"] = "default-src 'none'; script-src 'unsafe-eval'"
    return response
