from django import forms

from .images import MAX_PHOTO_MB, MAX_PHOTOS, prepare_photo
from .models import Equipment, EquipmentPhoto, EquipmentStatus


class MultiplePhotoInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class PhotoField(forms.FileField):
    def clean(self, data, initial=None):
        if not data:
            return []
        if len(data) > MAX_PHOTOS:
            raise forms.ValidationError("Можно выбрать до %(limit)s фото.", params={"limit": MAX_PHOTOS})

        clean_file = super().clean
        return [prepare_photo(clean_file(upload)) for upload in data]


class EquipmentForm(forms.ModelForm):
    status = forms.ChoiceField(
        label="Состояние", choices=EquipmentStatus.choices, widget=forms.RadioSelect,
    )
    photos = PhotoField(
        label="Добавить фотографии",
        required=False,
        help_text=f"До {MAX_PHOTOS} фото на карточку, по {MAX_PHOTO_MB} МБ на файл. JPEG, PNG или WebP.",
        widget=MultiplePhotoInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
    )
    remove_photos = forms.ModelMultipleChoiceField(
        label="Загруженные фотографии",
        queryset=EquipmentPhoto.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)

    class Meta:
        model = Equipment
        fields = ["name", "model", "location", "inventory_number", "responsible", "status"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial["revision"] = self.instance.version
            self.fields["remove_photos"].queryset = self.instance.photos.only("id")
        else:
            del self.fields["remove_photos"]
            del self.fields["revision"]


class RegistryFilterForm(forms.Form):
    q = forms.CharField(
        label="Поиск", max_length=160, required=False,
        widget=forms.SearchInput(attrs={"placeholder": "Название, модель или номер"}),
    )
    status = forms.ChoiceField(
        label="Состояние", choices=[("", "Все состояния"), *EquipmentStatus.choices],
        required=False,
    )
    location = forms.ChoiceField(label="Местонахождение", required=False)
    responsible = forms.ChoiceField(label="Ответственный", required=False)

    def __init__(self, data, *, equipment):
        super().__init__(data)
        for field, empty_label in (
            ("location", "Все местонахождения"),
            ("responsible", "Все ответственные"),
        ):
            values = equipment.order_by(field).values_list(field, flat=True).distinct()
            self.fields[field].choices = [
                ("", empty_label),
                *((value, value) for value in sorted(values, key=str.casefold)),
            ]


class QuickStatusForm(forms.Form):
    revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    status = forms.ChoiceField(choices=EquipmentStatus.choices, widget=forms.HiddenInput)
    comment = forms.CharField(
        label="Комментарий (необязательно)", max_length=300, required=False,
        help_text="До 300 символов.",
        widget=forms.Textarea(attrs={"rows": 3}),
    )
