from rest_framework import serializers


class IPReportAddressSerializer(serializers.Serializer):
    log_datetime = serializers.DateTimeField()
    ip_address = serializers.CharField()


class IPReportSimilarSerializer(serializers.Serializer):
    member_code = serializers.CharField()
    registered_ip_address = serializers.CharField()
    ip_address = IPReportAddressSerializer(many=True)


class IPReportAddressWithSimilarSerializer(serializers.Serializer):
    log_datetime = serializers.DateTimeField()
    ip_address = serializers.CharField()
    similar_ip_address = IPReportSimilarSerializer(many=True)


class IPReportSerializer(serializers.Serializer):
    member_code = serializers.CharField()
    registered_ip_address = serializers.CharField()
    ip_address = IPReportAddressWithSimilarSerializer(many=True)
