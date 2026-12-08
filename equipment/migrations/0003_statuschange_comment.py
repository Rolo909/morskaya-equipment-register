from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("equipment", "0002_equipment_search_text")]

    operations = [
        migrations.AddField(
            model_name="statuschange",
            name="comment",
            field=models.CharField(blank=True, max_length=300, verbose_name="Комментарий"),
        ),
    ]
