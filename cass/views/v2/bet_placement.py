from typing import Any, Dict, List, Tuple
import logging

from django.conf import settings
from django.db import transaction
from rest_framework import mixins, status, viewsets
from rest_framework.request import Request
from rest_framework.response import Response
import requests

from cass.exceptions import InsufficientWalletBalance
from cass.serializers import PlaceBetSerializer
from esports.authentication import PartnerAuthentication
from partner.models import PartnerAccount


LOGGER = logging.getLogger(__name__)


class BetPlacementViewSet(mixins.CreateModelMixin, viewsets.GenericViewSet):
    authentication_classes = (PartnerAuthentication,)
    serializer_class = PlaceBetSerializer

    def create(self, request: Request) -> Response:
        if isinstance(request.data, list):
            return self._create_bulk(request)
        return self._create_single(request)

    def _create_bulk(self, request: Request) -> Response:
        response_data = []
        has_error = False
        has_error, serializer_list = \
            self._get_validated_serializers(request.data)

        if has_error or not self._validate_balance(serializer_list):
            error_response = (
                (
                    {
                        'odds_id': serializer.initial_data.get('odds_id'),
                        'errors': serializer.errors
                    }
                    if (
                        hasattr(serializer, 'errors')
                        and serializer.errors
                    ) or not serializer.is_valid()
                    else serializer.data
                )
                for serializer
                in serializer_list  # pylint: disable=not-an-iterable
            )
            return Response(
                error_response,
                status=status.HTTP_400_BAD_REQUEST
            )

        for serializer in serializer_list:  # pylint: disable=not-an-iterable
            created, response = self._create_bet_placement(serializer)

            if not created:
                has_error = True
                response['odds_id'] = serializer.initial_data.get('odds_id')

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
        data = request.data
        data['partner_account'] = self.request.user.id
        serializer = PlaceBetSerializer(
            data=data,
            context={'request': self.request, 'version': 2}
        )
        created, response = self._create_bet_placement(serializer)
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
            serializer: PlaceBetSerializer
    ) -> Tuple[bool, Dict[str, Any]]:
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

    def _get_validated_serializers(
            self,
            data_list: List[Dict[Any, Any]]
    ) -> Tuple[bool, List[PlaceBetSerializer]]:
        serializers = []
        has_error = False
        for data in data_list:
            data['partner_account'] = self.request.user.id
            serializer = PlaceBetSerializer(
                data=data,
                context={'request': self.request, 'version': 2}
            )
            if not serializer.is_valid():
                has_error = True
            serializers.append(serializer)

        return has_error, serializers

    def _validate_balance(
            self,
            serializer_list: List[PlaceBetSerializer]
    ) -> bool:
        total_bet_amount = sum((
            serializer.validated_data.get('bet_amount', 0)
            for serializer in serializer_list
        ))

        error_str = ''
        with transaction.atomic():
            account = PartnerAccount.objects.select_for_update().get(
                id=self.request.user.id
            )

            wallet_balance = account.wallet_balance
            if wallet_balance < total_bet_amount:
                error_str = (
                    "partner_account_id #{0} is betting more than "
                    "it's balance. Bet={1}, Balance={2}".format(
                        self.request.user.id,
                        total_bet_amount,
                        wallet_balance
                    )
                )

        if error_str:
            for serializer in serializer_list:
                if not hasattr(serializer, 'errors'):
                    setattr(serializer, 'errors', {})
                if 'bet_amount' not in serializer.errors:
                    serializer.errors['bet_amount'] = []

                serializer.errors['bet_amount'].append(error_str)

        return not error_str

    @staticmethod
    def _send_to_socket(data: Dict[Any, Any]) -> None:
        try:
            response = requests.post(settings.SOCKET_URL, json=data)
            if response.status_code < 200 or response.status_code > 299:
                LOGGER.warning(
                    'Got a %s while POSTing data: %s',
                    response.status_code,
                    data
                )
        except Exception:
            LOGGER.exception('Unable to POST data into socket')
