from rest_framework import serializers


class WagerEnquiryQueryParamSerializer(serializers.Serializer):
    from_date = serializers.DateField(required=False)
    to_date = serializers.DateField(required=False)
    partner_id = serializers.IntegerField(required=False)
    member_code = serializers.CharField(required=False)
    bet_id = serializers.UUIDField(required=False)
    game_type_id = serializers.IntegerField(required=False)
    wager_no = serializers.UUIDField(required=False)
    event_id = serializers.IntegerField(required=False)
    enquiry_status = serializers.CharField(required=False)
    q_bet_type = serializers.CharField(required=False)


