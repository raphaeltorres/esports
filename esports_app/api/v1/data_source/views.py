from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
import logging

from django.db import transaction
from marshmallow import ValidationError
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.request import Request
from rest_framework.response import Response

from competition.models import Competition, Event, Participant

from . import validators
from .esports_client import EsportsClient
from .serializers import ProcessDataSourceQueryParamSerializer
from .sources.abios import AbiosDataSource


LOGGER = logging.getLogger(__name__)


class ProcessDataSourceViewSet(viewsets.ViewSet):
    permission_classes = (IsAuthenticated, IsAdminUser)

    DATA_SOURCE_CLASS_MAP = {
        'abios': AbiosDataSource
    }

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.esports_client = EsportsClient()

    def create(self, request: Request) -> Response:
        q_serializer = ProcessDataSourceQueryParamSerializer(
            data=request.query_params
        )
        q_serializer.is_valid(raise_exception=True)

        created, info = self._process_data(
            q_serializer.validated_data['source'],
            q_serializer.validated_data['start_date'],
            q_serializer.validated_data['end_date']
        )

        return Response(
            info,
            status=(
                status.HTTP_201_CREATED
                if created else status.HTTP_400_BAD_REQUEST
            )
        )

    def _process_data(
            self,
            source_name: str,
            start_date: datetime,
            end_date: datetime
    ) -> Tuple[bool, Dict[str, Any]]:
        source = self.DATA_SOURCE_CLASS_MAP[source_name]()

        self.esports_client.login()
        for competition in source.get_competitions(start_date, end_date):
            events_list = competition.pop('events')
            valid, data = self._validate_sourced_data(
                validators.Competition,
                competition
            )
            if not valid:
                continue

            succeed, created_competition = \
                    self.esports_client.create_competition(data)
            if not succeed:
                LOGGER.debug(
                    'Unable to create competition %s, %s',
                    data['source'],
                    data['source_id']
                )
                continue

            LOGGER.debug(
                'Created competition %s, %s, %s, <<<<<---- %s',
                data['source'],
                data['source_id'],
                data,
                competition
            )

            self._create_events(created_competition, events_list)

        return True, {'status': 'success'}

    def _create_events(
            self,
            competition: Dict[str, Any],
            sourced_events_list: List[Dict[str, Any]]
    ) -> None:
        for sourced_event in sourced_events_list:
            sourced_event['max_bet'] = sourced_event.get('max_bet', 10000)
            sourced_event['max_payout'] = sourced_event.get(
                'max_payout', 10000
            )
            is_valid, data = self._validate_sourced_data(
                validators.Event,
                sourced_event
            )
            if not is_valid or not data:
                continue

            home_participant = None
            away_participant = None

            if data.get('home_participant'):
                home_participant = self._create_participant(
                    data.get('home_participant')
                )
            if data.get('away_participant'):
                away_participant = self._create_participant(
                    data.get('away_participant')
                )

            if not home_participant or not away_participant:
                LOGGER.warning(
                    'Not going to create event source_id: %s with '
                    'no home/away participant (%s | %s)',
                    data.get('source_id'), home_participant, away_participant
                )
                continue

            data['competition'] = competition['id']
            data['home_participant'] = (
                home_participant.get('id')
                if home_participant else None
            )
            data['away_participant'] = (
                away_participant.get('id')
                if away_participant else None
            )
            data['ground_type'] = 'Neutral'
            success, event = self.esports_client.create_event(data)
            if not success:
                LOGGER.warning('Unable to create event %s', data)
            else:
                LOGGER.debug(
                    'Created/updated event %s, %s',
                    data.get('source'), data.get('source_id')
                )

    def _create_participant(
            self,
            sourced_participant: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        is_valid, data = self._validate_sourced_data(
            validators.Participant, sourced_participant
        )

        if not is_valid or not data:
            return None

        success, participant = self.esports_client.create_participant(
            sourced_participant
        )
        if not success:
            LOGGER.warning(
                'Unable to create participant %s', sourced_participant
            )
        else:
            LOGGER.debug(
                'Created/updated participant %s, %s',
                data.get('source'), data.get('source_id')
            )
        return participant if success else None


    def _validate_sourced_data(
            self,
            validator,
            data: Dict[str, Any]
    ) -> Tuple[bool, Optional[Dict[str, Any]]]:
        # preparing for marshmallow v3, always strict=True
        try:
            result = validator(strict=True).load(data)
            return True, result.data
        except ValidationError as error:
            LOGGER.warning(
                'Invalid event data: %s | %s', error.messages, data
            )
            return False, None
