from django.db import models
import uuid

class ProcessTask(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    status = models.CharField(max_length=20, default='PENDING')
    result_text = models.TextField(blank=True, null=True)
    audio_url = models.URLField(blank=True, null=True)
    error_message = models.TextField(blank=True, null=True)
    evaluation_metrics = models.JSONField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.id} - {self.status}"
