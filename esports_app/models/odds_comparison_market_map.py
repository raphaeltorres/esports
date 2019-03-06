from django.db import models

from market.models import MarketType

from .base import DateTimeTrackedModel


class OddsComparisonMarketMap(DateTimeTrackedModel):
    source_name = models.CharField(max_length=64)
    source_game = models.CharField(max_length=64)
    source_market_name = models.CharField(max_length=64)
    market_type = models.ForeignKey(
        MarketType,
        on_delete=models.CASCADE,
        related_name='odds_comparison_market_maps'
    )

    class Meta:
        verbose_name = 'Odds Comparison Market Map'
        verbose_name_plural = 'Odds Comparison Market Maps'
        unique_together = (
            ('source_name', 'source_game', 'source_market_name'),
        )

    def __str__(self) -> str:
        return '{} - {} - {}'.format(
            self.source_name, self.source_game, self.source_market_name
        )
