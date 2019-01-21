from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
import logging

from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.request import Request
from rest_framework.response import Response

from competition.models import Competition, Event, Participant
from esports_app.tasks import integrate_source_data

from .serializers import ProcessDataSourceQueryParamSerializer
from .data_processor import DataProcessor


LOGGER = logging.getLogger(__name__)


class ProcessDataSourceViewSet(viewsets.ViewSet):
    permission_classes = (IsAuthenticated, IsAdminUser)

    def create(self, request: Request) -> Response:
        q_serializer = ProcessDataSourceQueryParamSerializer(
            data=request.query_params
        )
        q_serializer.is_valid(raise_exception=True)

        integrate_source_data.delay(
            q_serializer.validated_data['source'],
            q_serializer.validated_data['start_date'],
            q_serializer.validated_data['end_date']
        )

        #created, info = DataProcessor().process_data(
        #    q_serializer.validated_data['source'],
        #    q_serializer.validated_data['start_date'],
        #    q_serializer.validated_data['end_date']
        #)

        return Response()
