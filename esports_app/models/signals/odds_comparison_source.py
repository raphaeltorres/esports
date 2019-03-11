from datetime import timedelta
import logging

from django.db.models import Q
from django.db.models.signals import post_save
from django.dispatch import receiver

from esports_app.models import (
    OddsComparisonGameMap,
    OddsComparisonMarketMap,
    OddsComparisonSource,
)
from competition.models import Event


LOGGER = logging.getLogger(__name__)


@receiver(
    post_save,
    sender=OddsComparisonSource,
    dispatch_uid='odds_comparison_source_set_event_id'
)
def odds_comparison_source_event_id(sender, instance, **kwargs):
    if getattr(instance, '_event_id_processed', False):
        return

    source_participant_names = (
        instance.odds_comparison_participants
        .all().values_list('source_name', flat=True)
    )
    if len(source_participant_names) < 2:
        LOGGER.info(
            'OddsComparisonSource: %s has %s participants: %s.',
            instance.pk, len(source_participant_names),
            source_participant_names
        )
        return

    event_queryset = Event.objects.filter(
        event_date__range=(
            instance.source_event_date - timedelta(minutes=15),
            instance.source_event_date + timedelta(minutes=15)
        )
    )
    if instance.odds_comparison_game_map:
        event_queryset = event_queryset.filter(
            Q(competition__game_type__name=instance.source_game)
            | Q(competition__game_type=instance.odds_comparison_game_map.game_type)
        )
    else:
        event_queryset = event_queryset.filter(
            competition__game_type__name=instance.source_game
        )
    event_queryset = event_queryset.filter(
        (
            (
                Q(home_participant__name__iexact=source_participant_names[0])
                | Q(home_participant__aliases__alias__iexact=source_participant_names[0])
            )
            & (
                Q(away_participant__name__iexact=source_participant_names[1])
                | Q(away_participant__aliases__alias__iexact=source_participant_names[1])
            )
        )
        | (
            (
                Q(home_participant__name__iexact=source_participant_names[1])
                | Q(home_participant__aliases__alias__iexact=source_participant_names[1])
            )
            & (
                Q(away_participant__name__iexact=source_participant_names[0])
                | Q(away_participant__aliases__alias__iexact=source_participant_names[0])
            )
        )
    )

    if not event_queryset.count():
        LOGGER.debug('No event found for odds-comparison-source %s', instance.pk)
        return

    instance._event_id_processed = True
    instance.event_id = event_queryset.values('id').first()['id']
    LOGGER.debug(
        'Event found for sourceID: %s -> eventID: %s',
        instance.pk, instance.event_id
    )
    instance.save()


@receiver(
    post_save,
    sender=OddsComparisonSource,
    dispatch_uid='odds_comparison_source_set_game_map'
)
def odds_comparison_source_game_map(sender, instance, **kwargs):
    if instance.odds_comparison_game_map:
        return

    if getattr(instance, '_receiver_game_map_processed', False):
        return

    instance.odds_comparison_game_map = OddsComparisonGameMap.objects.filter(
        source_name=instance.source_name,
        source_game=instance.source_game
    ).first()

    instance._receiver_game_map_processed = True
    instance.save()
