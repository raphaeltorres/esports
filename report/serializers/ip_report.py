from rest_framework import serializers


class IPReportSerializer(serializers.Serializer):
    member_code = serializers.CharField()
    ip_address = serializers.CharField()
    count = serializers.IntegerField()
