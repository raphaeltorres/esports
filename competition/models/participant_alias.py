from django.db import models

from .models import Participant


class ParticipantAlias(models.Model):
    participant = models.ForeignKey(
        Participant,
        on_delete=models.CASCADE,
        related_name='aliases'
    )
    alias = models.CharField(max_length=64)
    date_time_created = models.DateTimeField(auto_now_add=True)
    date_time_modified = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Participant Alias'
        verbose_name_plural = 'Participant Aliases'
        unique_together = (
            ('participant', 'alias')
        )

    def __str__(self) -> str:
        return self.alias
