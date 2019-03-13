from typing import Any, Dict
import json
import logging

from django.db import transaction
from rest_framework import serializers

from esports_app.models import (
    OddsComparisonGameMap,
    OddsComparisonMarket,
    OddsComparisonMarketMap,
    OddsComparisonParticipant,
    OddsComparisonSource,
)


LOGGER = logging.getLogger(__name__)


class OddsComparisonParticipantSerializer(serializers.ModelSerializer):
    class Meta:
        model = OddsComparisonParticipant
        fields = (
            'id', 'odds_comparison_source_id',
            'source_name'
        )


class OddsComparisonMarketMapSerializer(serializers.ModelSerializer):
    class Meta:
        model = OddsComparisonMarketMap
        fields = '__all__'

    def to_representation(
        self, instance: OddsComparisonMarketMap
    ) -> Dict[str, Any]:
        data = super().to_representation(instance)
        if data.get('market_type'):
            data['market_type_name'] = instance.market_type.name

        return data


class OddsComparisonMarketSerializer(serializers.ModelSerializer):
    odds_data = serializers.JSONField()
    odds_comparison_market_map = OddsComparisonMarketMapSerializer(
        required=False
    )

    class Meta:
        model = OddsComparisonMarket
        fields = (
            'id', 'source_url', 'odds_comparison_source_id',
            'source_market_name', 'odds_data', 'odds_comparison_market_map',
            'date_time_created', 'date_time_modified',
        )
        read_only_fields = ('date_time_created', 'date_time_modified')

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        if ret['odds_data']:
            ret['odds_data'] = json.loads(ret['odds_data'])
        ret.pop('odds_comparison_source_id', None)
        return ret


class OddsComparisonGameMapSerializer(serializers.ModelSerializer):
    class Meta:
        model = OddsComparisonGameMap
        fields = '__all__'


class OddsComparisonSourceSerializer(serializers.ModelSerializer):
    odds_comparison_participants = \
            OddsComparisonParticipantSerializer(many=True)
    odds_comparison_markets = OddsComparisonMarketSerializer(many=True)
    odds_comparison_game_map = OddsComparisonGameMapSerializer(required=False)

    class Meta:
        model = OddsComparisonSource
        fields = (
            'id', 'source_name', 'source_event_date',
            'source_game', 'event_id', 'odds_comparison_participants',
            'odds_comparison_markets', 'odds_comparison_game_map',
            'date_time_created', 'date_time_modified'
        )
        read_only_fields = ('date_time_created', 'date_time_modified')

    @transaction.atomic
    def create(self, validated_data):
        LOGGER.debug('Creating with data: %s', validated_data)

        same_instance = OddsComparisonSource.get_same(
            validated_data.get('source_game'),
            validated_data.get('source_name'),
            validated_data.get('source_event_date'),
            [
                participant for participant in
                validated_data.get('odds_comparison_participants', [])
            ]
        )

        if same_instance:
            return self.update(same_instance, validated_data)

        participants = validated_data.pop('odds_comparison_participants', [])
        markets = validated_data.pop('odds_comparison_markets', [])
        instance = OddsComparisonSource.objects.create(**validated_data)
        if participants:
            for p in participants:
                OddsComparisonParticipant.objects.create(
                    odds_comparison_source=instance, **p
                )
        if markets:
            for m in markets:
                source_market_name = m.pop('source_market_name')
                source_url = m.pop('source_url')
                OddsComparisonMarket.objects.get_or_create(
                    odds_comparison_source=instance,
                    source_market_name=source_market_name,
                    source_url=source_url,
                    defaults=m
                )
        instance.save()
        instance.refresh_from_db()
        return instance

    @transaction.atomic
    def update(self, instance, validated_data):
        participants = validated_data.pop('odds_comparison_participants', [])
        markets = validated_data.pop('odds_comparison_markets', [])
        for key, value in validated_data.items():
            setattr(instance, key, value)
        instance.save()
        if participants:
            for p in participants:
                source_name = p.pop('source_name')
                obj, created = OddsComparisonParticipant.objects.get_or_create(
                    odds_comparison_source=instance,
                    source_name=source_name,
                    defaults=p
                )
                if not created:
                    for key, value in p.items():
                        setattr(obj, key, value)
                    obj.save()
        if markets:
            for m in markets:
                source_market_name = m.pop('source_market_name')
                source_url = m.pop('source_url')

                queryset = OddsComparisonMarket.objects.filter(
                    odds_comparison_source=instance,
                    source_market_name=source_market_name,
                    source_url=source_url
                )

                obj = None
                if queryset.exists():
                    obj = queryset.first()
                else:
                    obj = OddsComparisonMarket.objects.create(
                        odds_comparison_source=instance,
                        source_market_name=source_market_name,
                        source_url=source_url,
                        **m
                    )

                for key, value in m.items():
                    setattr(obj, key, value)
                obj.save()
        instance.refresh_from_db()
        return instance

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        ret['odds_comparison_participants'] = [
            p['source_name']
            for p in
            ret['odds_comparison_participants']
        ]
        return ret


class OddsComparisonSourceQueryParamsSerializer(serializers.Serializer):
    event_id = serializers.IntegerField(required=False)
    source_name = serializers.CharField(required=False, max_length=64)
    event_start_date = serializers.DateTimeField(required=False)
    event_end_date = serializers.DateTimeField(required=False)
    source_url = serializers.URLField(required=False)
    source_game = serializers.CharField(required=False)
    source_event_date = serializers.CharField(required=False)
    source_participants = serializers.ListField(
        required=False,
        child=serializers.CharField()
    )
    crawl = serializers.BooleanField(required=False, default=False)
    crawl_async = serializers.BooleanField(required=False, default=True)

    def validate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        if 'event_start_date' in data or 'event_end_date' in data:
            data = self._validate_event_date_range(data)
        return data

    def _validate_event_date_range(
            self, data: Dict[str, Any]
    ) -> Dict[str, Any]:
        if 'event_start_date' in data and 'event_end_date' not in data:
            return data
        if 'event_start_date' not in data and 'event_end_date' not in data:
            return data

        if data['event_start_date'] > data['event_end_date']:
            raise serializers.ValidationError(
                'event_start_date must be earlier than event_end_date'
            )
        return data
