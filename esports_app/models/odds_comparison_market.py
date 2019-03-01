from django.db import models

from competition.models import Event

from .base import DateTimeTrackedModel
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

    class Meta:
        verbose_name = 'Odds Comparison Market'
        verbose_name_plural = 'Odds Comparison Markets'

    def __str__(self) -> str:
        return self.source_market_name
