from rest_framework import serializers


class EventV2QueryParamSerializer(serializers.Serializer):
    event_id = serializers.IntegerField(required=False)
    game_id = serializers.IntegerField(required=False)
    timing = serializers.CharField(required=False)
    date = serializers.DateField(required=False)


class GameLaunchV2QueryParamSerializer(serializers.Serializer):
    token = serializers.UUIDField(required=True)
    partner_member_token = serializers.CharField(required=True)

