from rest_framework import serializers


class WagerReportTransactionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    competition_name = serializers.CharField()
    competition_short_name = serializers.CharField()
    event_id = serializers.IntegerField()
    event_name = serializers.CharField()
    event_start_date = serializers.DateTimeField(
        required=False,
        allow_null=True
    )
    datetime = serializers.DateTimeField()
    partner = serializers.CharField()
    member_code = serializers.CharField()
    game_type_name = serializers.CharField()
    game_market_name = serializers.CharField()
    bet_type_name = serializers.CharField()
    bet_selection = serializers.CharField()
    bet_id = serializers.UUIDField()
    combo = serializers.BooleanField(required=False, default=False)
    combo_id = serializers.UUIDField(required=False, allow_null=True)
    settlement_date = serializers.DateTimeField(
        required=False,
        allow_null=True
    )
    stake_f = serializers.DecimalField(
        source='stake-f',
        required=False,
        max_digits=21,
        decimal_places=2,
        coerce_to_string=False
    )
    stake_l = serializers.CharField(
        source='stake-l',
        required=False,
        allow_blank=True
    )
    earnings_f = serializers.DecimalField(
        source='earnings-f',
        required=False,
        max_digits=21,
        decimal_places=2,
        allow_null=True,
        coerce_to_string=False
    )
    earnings_l = serializers.CharField(
        source='earnings-l',
        required=False,
        allow_blank=True,
        allow_null=True
    )
    combo_amount = serializers.DecimalField(
        required=False,
        max_digits=21,
        decimal_places=2,
        allow_null=True,
        coerce_to_string=False
    )
    cancel_datetime = serializers.DateTimeField(
        required=False,
        allow_null=True
    )
    odds = serializers.DecimalField(
        required=False,
        max_digits=21,
        decimal_places=2,
        allow_null=True,
        coerce_to_string=False
    )
    euro_odds = serializers.DecimalField(
        required=False,
        max_digits=21,
        decimal_places=2,
        allow_null=True,
        coerce_to_string=False
    )
    combo_odds = serializers.DecimalField(
        required=False,
        max_digits=21,
        decimal_places=2,
        allow_null=True,
        coerce_to_string=False
    )
    selection_won = serializers.CharField()
    result = serializers.CharField(
        required=False,
        allow_null=True,
        allow_blank=True
    )
    country = serializers.CharField(required=False, allow_null=True)
    ip_address = serializers.IPAddressField(required=False, allow_null=True)
    handicap_value = serializers.FloatField(required=False, allow_null=True)
    result_detail = serializers.CharField(required=False, allow_null=True)

    def to_representation(self, obj):
        data_repr = super().to_representation(obj)
        data_repr['stake-f'] = data_repr.pop('stake_f')
        data_repr['stake-l'] = data_repr.pop('stake_l')
        data_repr['earnings-f'] = data_repr.pop('earnings_f')
        data_repr['earnings-l'] = data_repr.pop('earnings_l')
        return data_repr
