from django.db import models
import uuid
import logging
from datetime import datetime
# Import convert_to_fhir function

logger = logging.getLogger(__name__)

def convert_to_fhir(content,uuid):
    logger.info(f'[{datetime.now()}] Converting content to FHIR format for UUID: {uuid}')
    logger.warning('This conversion is only a placeholder')
    return content


# Create your models here.
class RawExam(models.Model):
    class Type(models.TextChoices):
        Blood = 'blood',
        Urine = 'urine'

    uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    fullname = models.CharField(max_length=50)
    sex = models.CharField(max_length=10)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    machine = models.CharField(max_length=30)
    downloaded_at = models.DateTimeField(null=True, blank=True)
    machine_id = models.CharField(max_length=50)
    content = models.JSONField()
    status = models.CharField(default='pending')
    fhir_content = models.JSONField(null=True, blank=True)
    type = models.CharField(max_length=10, choices=Type.choices)
    def save(self, *args, **kwargs):
        try:
            output = convert_to_fhir(self.content)
            self.fhir_content = output
        except Exception as e:
            self.status = 'error'
            logger.error(f'[{datetime.now()}] Error converting content to FHIR format for UUID: {self.uuid}. Error: {e}')
        finally:
            super().save(*args, **kwargs)


