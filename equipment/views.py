from django.core.exceptions import ValidationError
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from .forms import EquipmentForm
from .models import Equipment, EquipmentPhoto
from .registry import registry_context
from .services import save_equipment
from .weather import get_weather


@require_safe
def home(request):
    return render(request, "home.html", registry_context(request.GET))


@require_safe
def rostov_weather(request):
    response = JsonResponse(get_weather())
    response["Cache-Control"] = "no-store"
    return response


@require_safe
def equipment_detail(request, pk):
    equipment = get_object_or_404(Equipment, pk=pk)
    return render(request, "equipment/detail.html", {
        "equipment": equipment,
        "photos": equipment.photos.only("id"),
        "changes": equipment.status_changes.all(),
    })


@require_http_methods(["GET", "POST"])
def equipment_form(request, pk=None):
    equipment = get_object_or_404(Equipment, pk=pk) if pk is not None else None
    editing = equipment is not None
    status_code = 200

    if request.method == "POST":
        form = EquipmentForm(request.POST, request.FILES, instance=equipment)
        if form.is_valid():
            try:
                saved = save_equipment(
                    form.instance,
                    revision=form.cleaned_data.get("revision"),
                    new_photos=form.cleaned_data["photos"],
                    remove_photo_ids=[photo.pk for photo in form.cleaned_data.get("remove_photos", ())],
                )
            except ValidationError as error:
                form.add_error(None, error)
                if getattr(error, "code", None) == "stale_equipment":
                    status_code = 409
            else:
                return redirect("equipment_detail", pk=saved.pk)
    else:
        form = EquipmentForm(instance=equipment)

    return render(request, "equipment/form.html", {
        "form": form,
        "editing": editing,
        "equipment_id": pk,
        "reselect_photos": bool(request.FILES),
    }, status=status_code)


@require_safe
def equipment_photo(request, pk):
    photo = get_object_or_404(EquipmentPhoto.objects.only("image"), pk=pk)
    response = HttpResponse(bytes(photo.image), content_type="image/jpeg")
    response["Cache-Control"] = "private, no-store"
    return response
