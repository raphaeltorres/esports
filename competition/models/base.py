from django.db import models


class BaseSourcedDataModel(models.Model):
    source = models.CharField(max_length=64, blank=True, null=True)
    # we're not sure of ID type here since this is coming from data providers
    source_id = models.CharField(max_length=64, blank=True, null=True)

    class Meta:
        abstract = True
