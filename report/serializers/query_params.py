from typing import Any, Dict

from rest_framework import serializers


class WagerEnquiryQueryParamSerializer(serializers.Serializer):
    from_date = serializers.DateField(required=False)
    to_date = serializers.DateField(required=False)
    partner_id = serializers.IntegerField(required=False)
    member_code = serializers.CharField(required=False)
    bet_id = serializers.CharField(required=False)
    game_type_id = serializers.IntegerField(required=False)
    wager_no = serializers.CharField(required=False)
    event_id = serializers.IntegerField(required=False)
    enquiry_status = serializers.CharField(required=False)
    ticket_type = serializers.CharField(required=False)
    bet_type = serializers.CharField(required=False)


    def validate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        data = self._validate_date_range(data)
        return data

    def _validate_date_range(self, data: Dict[str, Any]) -> Dict[str, Any]:
        if 'from_date' not in data or 'to_date' not in data:
            return data

        if data['from_date'] > data['to_date']:
            raise serializers.ValidationError(
                'Invalid date range. to_date must be earlier than from_date.'
            )

        return data

    def validate_wager_no(self, value: str) -> str:
        if value == '':
            raise serializers.ValidationError(
                'Invalid wager_no value'
            )
        return value

    def validate_bet_id(self, value: str) -> str:
        if value == '':
            raise serializers.ValidationError(
                'Invalid bet_id value'
            )
        return value
