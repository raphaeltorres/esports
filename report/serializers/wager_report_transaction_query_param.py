from typing import Any, Dict

from rest_framework import serializers


class WagerReportTransactionQueryParamSerializer(serializers.Serializer):
    from_date = serializers.DateField(
        required=False,
        allow_null=True,
    )
    to_date = serializers.DateField(
        required=False,
        allow_null=True,
    )
    partner_id = serializers.IntegerField(
        required=False,
        allow_null=True,
    )
    member_code = serializers.CharField(
        required=False,
        allow_null=True,
        allow_blank=True
    )
    bet_id = serializers.IntegerField(
        required=False,
        allow_null=True,
    )
    game_type_id = serializers.IntegerField(
        required=False,
        allow_null=True,
    )
    wager_no = serializers.IntegerField(
        required=False,
        allow_null=True,
    )
    event_id = serializers.IntegerField(
        required=False,
        allow_null=True,
    )
    ticket_type = serializers.CharField(
        required=False,
        allow_null=True,
        allow_blank=True
    )
    enquiry_status = serializers.CharField(
        required=False,
        allow_null=True,
        allow_blank=True
    )

    def validate(self, data: Dict[Any, Any]) -> Dict[Any, Any]:
        from_date = data.get('from_date')
        to_date = data.get('to_date')
        if (
            (from_date and not to_date)
            or (not from_date and to_date)
        ):
            raise serializers.ValidationError(
                'Both from_date & to_date must be provided if either one '
                'of them is in the query param.'
            )

        return data

    def validate_ticket_type(self, data: str) -> str:
        if not data:
            return data
        data = data.lower()
        if data not in ['live', 'db', 'all']:
            raise serializers.ValidationError(
                "Invalid ticket_type query param value. "
                "Must be one of ['live', 'db']"
            )
        return data

    def validate_enquiry_status(self, data: str) -> str:
        if not data:
            return data

        data = data.lower()
        if data not in ['unsettled', 'settled']:
            raise serializers.ValidationError(
                "Invalid enquiry query param value. "
                "Must be one of ['unsettled', 'settled']"
            )
        return data

