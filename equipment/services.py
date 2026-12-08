from django.core.exceptions import ValidationError
from django.db import transaction

from .images import MAX_PHOTOS
from .models import Equipment, EquipmentPhoto, StatusChange


@transaction.atomic
def save_equipment(equipment, *, revision, new_photos, remove_photo_ids):
    previous_status = ""
    if equipment.pk:
        current = Equipment.objects.get(pk=equipment.pk)
        _check_revision(current, revision)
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
    _record_transition(equipment, previous_status)
    return equipment


@transaction.atomic
def update_equipment_status(pk, *, revision, status, comment):
    equipment = Equipment.objects.get(pk=pk)
    _check_revision(equipment, revision)
    if equipment.status != status:
        previous_status = equipment.status
        equipment.status = status
        equipment.version += 1
        equipment.save(update_fields=["status", "version", "updated_at"])
        _record_transition(equipment, previous_status, comment)


def _check_revision(equipment, revision):
    if revision != equipment.version:
        raise ValidationError(
            "Карточка уже изменилась. Откройте актуальную версию и повторите правки.",
            code="stale_equipment",
        )


def _record_transition(equipment, previous_status, comment=""):
    if previous_status != equipment.status:
        StatusChange.objects.create(
            equipment=equipment, previous_status=previous_status,
            new_status=equipment.status, comment=comment,
        )
