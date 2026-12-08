from django.db import models


class EquipmentStatus(models.TextChoices):
    WORKING = "working", "Исправно"
    BROKEN = "broken", "Неисправно"


class Equipment(models.Model):
    name = models.CharField("Название", max_length=160)
    model = models.CharField("Модель", max_length=120)
    location = models.CharField("Местонахождение", max_length=160)
    inventory_number = models.CharField("Инвентарный номер", max_length=80)
    inventory_number_key = models.CharField(max_length=240, unique=True, editable=False)
    responsible = models.CharField("Ответственный сотрудник", max_length=160)
    status = models.CharField("Состояние", max_length=7, choices=EquipmentStatus.choices)
    search_text = models.TextField(blank=True, editable=False)
    version = models.PositiveIntegerField(default=1, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class EquipmentPhoto(models.Model):
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="photos")
    image = models.BinaryField()

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return f"Фото {self.pk}"


class StatusChange(models.Model):
    equipment = models.ForeignKey(
        Equipment, on_delete=models.CASCADE, related_name="status_changes"
    )
    previous_status = models.CharField(max_length=7, choices=EquipmentStatus.choices, blank=True)
    new_status = models.CharField(max_length=7, choices=EquipmentStatus.choices)
    changed_at = models.DateTimeField(auto_now_add=True)
    comment = models.CharField("Комментарий", max_length=300, blank=True)

    class Meta:
        ordering = ["-changed_at", "-pk"]
