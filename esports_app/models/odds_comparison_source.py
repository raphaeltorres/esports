from typing import List
from datetime import datetime

from django.db import models

from competition.models import Event

from .base import DateTimeTrackedModel
from .odds_comparison_game_map import OddsComparisonGameMap
from .odds_comparison_market_map import OddsComparisonMarketMap


class OddsComparisonSource(DateTimeTrackedModel):
    source_game = models.CharField(max_length=32)
    source_name = models.CharField(
        max_length=32, default='',
        blank=True, db_index=True
    )
    source_event_date = models.DateTimeField(db_index=True)
    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name='odds_comparison_sources',
        null=True,
        blank=True
    )
    odds_comparison_game_map = models.ForeignKey(
        OddsComparisonGameMap,
        on_delete=models.CASCADE,
        related_name='odds_comparison_sources',
        null=True,
        blank=True
    )
    odds_comparison_market_map = models.ForeignKey(
        OddsComparisonMarketMap,
        on_delete=models.CASCADE,
        related_name='odds_comparison_sources',
        null=True,
        blank=True
    )

    class Meta:
        index_together = (
            ('event', 'source_game'),
        )
        verbose_name = 'Odds Comparison Source'
        verbose_name_plural = 'Odds Comparison Sources'
        ordering = ['-source_event_date']

    def __str__(self) -> str:
        return '{} - {}'.format(
            self.source_name, self.source_game
        )

    @staticmethod
    def get_same(
            source_game: str,
            source_name: str,
            source_event_date: datetime,
            source_participant_names: List[str]
    ) -> 'OddsComparisonSource':
        queryset = OddsComparisonSource.objects.filter(
            source_game=source_game,
            source_name=source_name,
            source_event_date=source_event_date
        )
        for participant in source_participant_names:
            queryset = queryset.filter(
                odds_comparison_participants__source_name=participant
            )
        return queryset.first()
