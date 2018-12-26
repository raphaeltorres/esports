from typing import Any, Dict, Tuple
import logging

from django.conf import settings
from rest_framework import mixins, status, viewsets
from rest_framework.request import Request
from rest_framework.response import Response
import requests

from cass.exceptions import InsufficientWalletBalance
from cass.serializers import PlaceBetSerializer
from esports.authentication import PartnerAuthentication


LOGGER = logging.getLogger(__name__)


class BetPlacementViewSet(mixins.CreateModelMixin, viewsets.GenericViewSet):
    authentication_classes = (PartnerAuthentication,)

    def create(self, request: Request) -> Response:
        if isinstance(request.data, list):
            return self._create_bulk(request)
        return self._create_single(request)

    def _create_bulk(self, request: Request) -> Response:
        response_data = []
        has_error = False
        for data in request.data:
            created, response = self._create_bet_placement(data)

            if not created:
                has_error = True
                response['odds_id'] = data.get('odds_id')

            response_data.append(response)

        return Response(
            response_data,
            status=(
                status.HTTP_201_CREATED
                if not has_error
                else status.HTTP_400_BAD_REQUEST
            )
        )

    def _create_single(self, request: Request) -> Response:
        created, response = self._create_bet_placement(request.data)
        return Response(
            response,
            status=(
                status.HTTP_201_CREATED
                if created
                else status.HTTP_400_BAD_REQUEST
            )
        )

    def _create_bet_placement(
            self,
            data: Dict[Any, Any]
    ) -> Tuple[bool, Dict[Any, Any]]:
        data['partner_account'] = self.request.user.id
        serializer = PlaceBetSerializer(
            data=data,
            context={'request': self.request, 'version': 2}
        )
        if not serializer.is_valid():
            return False, {'errors': serializer.errors}

        try:
            serializer.save()
        except InsufficientWalletBalance:
            return False, {
                'errors': {
                    'partner_account': ['钱包余额不足']
                }
            }

        self._push_data(serializer.data)

        return True, serializer.data

    def _push_data(self, data: Dict[Any, Any]) -> None:
        bet_handicap = data['odds'].pop('bet_handicap_value')
        handicap_value = data['odds'].pop('handicap_value')
        data['odds'].update({'handicap_value': bet_handicap})
        odds_data = {
            "room": "odds",
            "event": "update",
            "data": data['odds']
        }
        self._send_to_socket(odds_data)

        data['odds'].update({'handicap_value': handicap_value})
        bet_data = {
            "room": "bets",
            "event": "order",
            "data": data
        }
        self._send_to_socket(bet_data)

    @staticmethod
    def _send_to_socket(data: Dict[Any, Any]) -> None:
        try:
            response = requests.post(settings.SOCKET_URL, json=data)
            if response.status_code < 200 or response.status_code > 299:
                logging.warning(
                    'Got a %s while POSTing data: %s',
                    response.status_code,
                    data
                )
        except Exception:
            logging.exception('Unable to POST data into socket')
