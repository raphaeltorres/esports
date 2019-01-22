from datetime import timedelta
from typing import Any, Dict

from rest_framework import serializers


class ProcessDataSourceQueryParamSerializer(serializers.Serializer):
    AVAILABLE_SOURCES = ['abios']

    source = serializers.CharField(required=False, default='abios')
    start_date = serializers.DateTimeField(required=True)
    end_date = serializers.DateTimeField(required=False)

    def validate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        data = self._validate_date_range(data)
        return data

    def _validate_date_range(self, data: Dict[str, Any]) -> Dict[str, Any]:
        if data.get('end_date') and data['end_date'] < data['start_date']:
            raise serializers.ValidationError(
                'end_date must be later than start_date'
            )
        elif not data.get('end_date'):
            data['end_date'] = data['start_date'] + timedelta(hours=24)

        return data

    def validate_source(self, data: str) -> str:
        if data not in self.AVAILABLE_SOURCES:
            raise serializers.ValidationError(
                'source must be one of {0}'.format(self.AVAILABLE_SOURCES)
            )

        return data
