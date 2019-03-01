from django.db import models

from competition.models import Participant

from .base import DateTimeTrackedModel
from .odds_comparison_source import OddsComparisonSource


class OddsComparisonParticipant(DateTimeTrackedModel):
    odds_comparison_source = models.ForeignKey(
        OddsComparisonSource,
        on_delete=models.CASCADE,
        related_name='odds_comparison_participants'
    )
    source_name = models.CharField(max_length=64)
    participant = models.ForeignKey(
        Participant,
        on_delete=models.CASCADE,
        related_name='odds_comparison_participants',
        null=True,
        blank=True
    )

    class Meta:
        verbose_name = 'Odds Comparion Participant'
        verbose_name_plural = 'Odds Comparion Participants'

    def __str__(self) -> str:
        return self.source_name
