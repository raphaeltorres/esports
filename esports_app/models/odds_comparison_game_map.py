from django.db import models

from game.models import GameType

from .base import DateTimeTrackedModel


class OddsComparisonGameMap(DateTimeTrackedModel):
    source_name = models.CharField(max_length=64)
    source_game = models.CharField(max_length=64)
    game_type = models.ForeignKey(
        GameType,
        on_delete=models.CASCADE,
        related_name='odds_comparison_game_maps'
    )

    class Meta:
        verbose_name = 'Odds Comparison Game Map'
        verbose_name_plural = 'Odds Comparison Game Maps'
        unique_together = (
            ('source_name', 'source_game'),
        )

    def __str__(self) -> str:
        return '{} - {}'.format(self.source_name, self.source_game)
