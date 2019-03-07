from datetime import timedelta
import logging

from django.db.models.signals import post_save
from django.dispatch import receiver

from esports_app.models import (
    OddsComparisonMarket,
    OddsComparisonMarketMap,
)


LOGGER = logging.getLogger(__name__)


@receiver(
    post_save,
    sender=OddsComparisonMarket,
    dispatch_uid='odds_comparison_market_set_market_map'
)
def odds_comparison_market_market_map(sender, instance, **kwargs):
    if instance.odds_comparison_market_map:
        return

    if getattr(instance, '_receiver_market_map_processed', False):
        return

    source = instance.odds_comparison_source
    if not source:
        return

    instance.odds_comparison_market_map = (
        OddsComparisonMarketMap.objects.filter(
            source_name=source.source_name,
            source_game=source.source_game,
            source_market_name=instance.source_market_name
        ).first()
    )

    instance._receiver_market_map_processed = True
    instance.save()
