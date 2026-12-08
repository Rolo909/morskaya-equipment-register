from django.core.exceptions import ValidationError
from django.db import transaction

from .images import MAX_PHOTOS
from .models import Equipment, EquipmentPhoto, StatusChange


@transaction.atomic
def save_equipment(equipment, *, revision, new_photos, remove_photo_ids):
    previous_status = ""
    if equipment.pk:
        current = Equipment.objects.get(pk=equipment.pk)
        if revision != current.version:
            raise ValidationError(
                "Карточка уже изменилась. Откройте актуальную версию и повторите правки.",
                code="stale_equipment",
            )
        previous_status = current.status
        remaining = current.photos.exclude(pk__in=remove_photo_ids).count()
        if remaining + len(new_photos) > MAX_PHOTOS:
            raise ValidationError({"photos": f"В карточке может быть не более {MAX_PHOTOS} фото."})
        equipment.version = current.version + 1

    equipment.inventory_number_key = equipment.inventory_number.casefold()
    duplicates = Equipment.objects.filter(inventory_number_key=equipment.inventory_number_key)
    if duplicates.exclude(pk=equipment.pk).exists():
        raise ValidationError({"inventory_number": "Этот инвентарный номер уже используется."})

    equipment.search_text = "\n".join((
        equipment.name, equipment.model, equipment.inventory_number,
        equipment.location, equipment.responsible,
    )).casefold()
    equipment.save()
    if remove_photo_ids:
        equipment.photos.filter(pk__in=remove_photo_ids).delete()
    if new_photos:
        EquipmentPhoto.objects.bulk_create(
            [EquipmentPhoto(equipment=equipment, image=image) for image in new_photos]
        )
    if previous_status != equipment.status:
        StatusChange.objects.create(
            equipment=equipment, previous_status=previous_status, new_status=equipment.status
        )
    return equipment
