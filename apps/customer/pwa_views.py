from pathlib import Path
from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render


def service_worker(request):
    worker_path = Path(settings.BASE_DIR) / "static" / "pwa" / "service-worker.js"
    response = HttpResponse(worker_path.read_text(encoding="utf-8"), content_type="application/javascripts")
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    return response


def offline_fallback(request):
    return render(request, "offline.html")