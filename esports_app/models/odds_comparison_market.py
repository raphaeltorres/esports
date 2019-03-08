from django.db import models

from competition.models import Event

from .base import DateTimeTrackedModel
from .odds_comparison_market_map import OddsComparisonMarketMap
from .odds_comparison_source import OddsComparisonSource


class OddsComparisonMarket(DateTimeTrackedModel):
    source_url = models.URLField(null=True)
    odds_comparison_source = models.ForeignKey(
        OddsComparisonSource,
        on_delete=models.CASCADE,
        related_name='odds_comparison_markets'
    )
    odds_data = models.TextField(default='{}')
    source_market_name = models.CharField(max_length=64)
    odds_comparison_market_map = models.ForeignKey(
        OddsComparisonMarketMap,
        on_delete=models.CASCADE,
        related_name='odds_comparison_markets',
        null=True,
        blank=True
    )

    class Meta:
        verbose_name = 'Odds Comparison Market'
        verbose_name_plural = 'Odds Comparison Markets'
        unique_together = (
            ('source_url', 'odds_comparison_source', 'source_market_name'),
        )

    def __str__(self) -> str:
        return self.source_market_name
