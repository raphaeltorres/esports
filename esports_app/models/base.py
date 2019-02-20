from django.db import models


class DateTimeTrackedModel(models.Model):
    date_time_created = models.DateTimeField(auto_now_add=True)
    date_time_modified = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
