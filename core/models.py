from django.db import models

# Create your models here.
class GeneralConfigData(models.Model_):
    processor_time_seconds = models.IntegerField()
    destiny_path = models.CharField(max_length=100)
    smb_conn_username = models.CharField(max_length=50)
    smp_conn_password = models.CharField(max_length=50)
    smp_conn_ip = models.CharField(max_length=50)
    def save(self, *args, **kwargs):
        self.pk = 1                      # override, dont allow new line on db
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        pass                             # prevent delete

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)   # get object
        return obj