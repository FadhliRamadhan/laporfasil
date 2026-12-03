from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("laporan", "0006_alter_laporan_deskripsi"),
    ]

    operations = [
        migrations.AddField(
            model_name="laporan",
            name="floor",
            field=models.CharField(
                choices=[
                    ("D", "Lantai Dasar (D)"),
                    ("1", "Lantai 1"),
                    ("2", "Lantai 2"),
                    ("3", "Lantai 3"),
                    ("4", "Lantai 4"),
                    ("5", "Lantai 5"),
                    ("6", "Lantai 6"),
                    ("7", "Lantai 7"),
                ],
                default="D",
                max_length=1,
            ),
        ),
        migrations.AddField(
            model_name="laporan",
            name="map_x",
            field=models.DecimalField(blank=True, decimal_places=3, max_digits=6, null=True),
        ),
        migrations.AddField(
            model_name="laporan",
            name="map_y",
            field=models.DecimalField(blank=True, decimal_places=3, max_digits=6, null=True),
        ),
    ]
