from django.db import migrations, models


def populate_search_text(apps, schema_editor):
    Equipment = apps.get_model("equipment", "Equipment")
    equipment = Equipment.objects.using(schema_editor.connection.alias)
    fields = ("name", "model", "inventory_number", "location", "responsible")
    last_pk = 0

    while batch := list(equipment.filter(pk__gt=last_pk).only(*fields).order_by("pk")[:500]):
        for item in batch:
            item.search_text = "\n".join(getattr(item, field) for field in fields).casefold()
        equipment.bulk_update(batch, ["search_text"])
        last_pk = batch[-1].pk


class Migration(migrations.Migration):
    dependencies = [("equipment", "0001_initial")]
    operations = [
        migrations.AddField(
            model_name="equipment",
            name="search_text",
            field=models.TextField(blank=True, editable=False),
        ),
        migrations.RunPython(populate_search_text, reverse_code=migrations.RunPython.noop),
    ]
