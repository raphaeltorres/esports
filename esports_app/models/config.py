import json

from django.db import models

from .base import DateTimeTrackedModel


class Config(DateTimeTrackedModel):
    name = models.CharField(max_length=64, unique=True)
    value = models.TextField()

    def __str__(self) -> str:
        return self.name

    @staticmethod
    def get_value_string(name: str, default: str) -> str:
        try:
            val = Config.objects.get(name=name).value
            return val if val else default
        except Config.DoesNotExist:
            return default

    @staticmethod
    def get_value_dict(name: str, default: str) -> str:
        try:
            val = Config.objects.get(name=name).value
            return json.loads(val) if val else default
        except Config.DoesNotExist:
            return default
