from django import forms

from .images import MAX_PHOTO_MB, MAX_PHOTOS, prepare_photo
from .models import Equipment, EquipmentPhoto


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
