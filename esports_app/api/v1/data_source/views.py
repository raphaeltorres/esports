from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime
import logging

from django.db import transaction
from rest_framework import viewsets
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework import status
from marshmallow import ValidationError

from competition.models import Competition, Event, Participant

from .serializers import ProcessDataSourceQueryParamSerializer
from .sources.abios import AbiosDataSource
from . import validators


LOGGER = logging.getLogger(__name__)


class ProcessDataSourceViewSet(viewsets.ViewSet):
    permission_classes = (IsAuthenticated, IsAdminUser)

    DATA_SOURCE_CLASS_MAP = {
        'abios': AbiosDataSource
    }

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

    @transaction.atomic
    def _process_data(
            self,
            source_name: str,
            start_date: datetime,
            end_date: datetime
    ) -> Tuple[bool, Dict[str, Any]]:
        source = self.DATA_SOURCE_CLASS_MAP[source_name]()

        for competition in source.get_competitions(start_date, end_date):
            events_list = competition.pop('events')
            valid, data = self._validate_sourced_data(
                validators.Competition,
                competition
            )
            if not valid:
                continue
            created_competition = self._create_competition(data)

            self._create_events(created_competition, events_list)

        return True, {'status': 'success'}

    def _create_competition(
            self,
            sourced_competition: Dict[str, Any]
    ) -> Competition:
        query = Competition.objects.filter(
            source=sourced_competition['source'],
            source_id=sourced_competition['source_id']
        )

        if query.exists():
            query.update(
                name=sourced_competition.get('name'),
                short_name=sourced_competition.get('short_name'),
                game_profile_id=sourced_competition.get('game_profile_id'),
                order_number=sourced_competition.get('order_number'),
                status=sourced_competition.get('status', True),
                game_type_id=sourced_competition.get('game_type_id'),
                combo_bet=sourced_competition.get('combo_bet', True),
                start_date=sourced_competition.get('start_date'),
                end_date=sourced_competition.get('end_date'),
                live_stream=sourced_competition.get('live_stream')
            )
            LOGGER.debug(
                'Updated competition %s, %s',
                sourced_competition['source'],
                sourced_competition['source_id']
            )
            return query.first()

        competition = Competition.objects.create(
            name=sourced_competition.get('name'),
            short_name=sourced_competition.get('short_name'),
            game_profile_id=sourced_competition.get('game_profile_id'),
            order_number=sourced_competition.get('order_number'),
            status=sourced_competition.get('status', True),
            game_type_id=sourced_competition.get('game_type_id'),
            combo_bet=sourced_competition.get('combo_bet', True),
            start_date=sourced_competition.get('start_date'),
            end_date=sourced_competition.get('end_date'),
            live_stream=sourced_competition.get('live_stream'),
            source=sourced_competition.get('source'),
            source_id=sourced_competition.get('source_id')
        )
        LOGGER.debug(
            'Created competition %s, %s',
            sourced_competition['source'],
            sourced_competition['source_id']
        )
        return competition

    def _create_events(
            self,
            competition: Competition,
            sourced_events_list: List[Dict[str, Any]]
    ) -> None:
        for sourced_event in sourced_events_list:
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

            query = Event.objects.filter(
                source=data['source'],
                source_id=data['source_id']
            )

            LOGGER.debug('Creating/updating event %s', data)
            if query.exists():
                query.update(
                    name=data.get('name'),
                    event_date=data.get('event_date'),
                    event_closed_date=data.get('event_closed_date'),
                    status=data.get('status', True),
                    game_profile_id=data.get('game_profile_id'),
                    live_stream=data.get('live_stream'),
                    home_participant_id=(
                        home_participant.id
                        if home_participant else None
                    ),
                    away_participant_id=(
                        away_participant.id
                        if away_participant else None
                    ),
                    competition_id=competition.id
                )
                LOGGER.debug(
                    'Event updated %s, %s',
                    data.get('source'), data.get('source_id'),
                )
            else:
                Event.objects.create(
                    name=data.get('name'),
                    event_date=data.get('event_date'),
                    event_closed_date=data.get('event_closed_date'),
                    status=data.get('status', True),
                    game_profile_id=data.get('game_profile_id'),
                    live_stream=data.get('live_stream'),
                    home_participant_id=(
                        home_participant.id
                        if home_participant else None
                    ),
                    away_participant_id=(
                        away_participant.id
                        if away_participant else None
                    ),
                    source=data.get('source'),
                    source_id=data.get('source_id'),
                    competition_id=competition.id
                )
                LOGGER.debug(
                    'Event created %s, %s',
                    data.get('source'), data.get('source_id'),
                )

    def _create_participant(
            self,
            sourced_participant: Dict[str, Any]
    ) -> Optional[Participant]:
        is_valid, data = self._validate_sourced_data(
            validators.Participant, sourced_participant
        )

        if not is_valid or not data:
            return None

        query = Participant.objects.filter(
            source=data.get('source'),
            source_id=data.get('source_id'),
        )

        if query.exists():
            query.update(
                name=data.get('name'),
                short_name=data.get('short_name'),
                game_type_id=data.get('game_type_id'),
                participant_type=data.get('participant_type'),
                status=data.get('status', True)
            )
            LOGGER.debug(
                'Participant updated %s, %s',
                data.get('source'), data.get('source_id'),
            )
            return query.first()

        participant = Participant.objects.create(
            name=data.get('name'),
            short_name=data.get('short_name'),
            game_type_id=data.get('game_type_id'),
            participant_type=data.get('participant_type'),
            status=data.get('status', True),
            source=data.get('source'),
            source_id=data.get('source_id'),
        )
        LOGGER.debug(
            'Participant created %s, %s',
            data.get('source'), data.get('source_id'),
        )
        return participant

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
