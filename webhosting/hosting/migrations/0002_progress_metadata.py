from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("hosting", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="hostingrequest", name="submitted_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="hostingrequest", name="creating_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="hostingrequest", name="deployed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="hostingrequest", name="completed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="hostingrequest", name="failure_message",
            field=models.CharField(blank=True, default="", max_length=300),
        ),
        migrations.AlterField(
            model_name="hostingrequest", name="status",
            field=models.CharField(
                choices=[
                    ("pending", "전달 대기"), ("submitted", "전달 완료"),
                    ("creating", "LXC 생성 중"), ("deployed", "배포 완료 · 도메인 대기"),
                    ("completed", "생성 완료"), ("failed", "생성 실패"),
                ],
                default="pending", max_length=20,
            ),
        ),
    ]
