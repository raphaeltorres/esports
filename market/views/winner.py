from datetime import datetime
from math import floor
import math

from rest_framework import generics, pagination, serializers

from competition.models import Odds
from esports.authentication import \
        EsportsAuthentication, \
        PartnerAuthentication


class SmallResultsSetPagination(pagination.PageNumberPagination):
    page_size = 16
    page_size_query_param = 'page_size'
    max_page_size = 100


class WinnerMarketWithNotSettledEventSerializer(serializers.ModelSerializer):
    competition_name = serializers.SerializerMethodField()
    event_name = serializers.SerializerMethodField()
    home_participant_name = serializers.SerializerMethodField()
    away_participant_name = serializers.SerializerMethodField()
    home_odds = serializers.SerializerMethodField()
    away_odds = serializers.SerializerMethodField()
    event_start_date = serializers.SerializerMethodField()

    class Meta:
        model = Odds
        fields = [
            'competition_name',
            'event_name',
            'home_participant_name',
            'away_participant_name',
            'home_odds',
            'away_odds',
            'event_start_date',
        ]

    def get_competition_name(self, odds: Odds) -> str:
        return odds.event.competition.name

    def get_event_name(self, odds: Odds) -> str:
        return odds.event.name

    def get_home_participant_name(self, odds: Odds) -> str:
        return odds.event.home_participant.name

    def get_away_participant_name(self, odds: Odds) -> str:
        return odds.event.away_participant.name

    def get_home_odds(self, odds: Odds) -> str:
        odds = odds.odds.get('home', 0)
        return self.convert_to_euro_odds(odds)

    def get_away_odds(self, odds: Odds) -> str:
        odds = odds.odds.get('away', 0)
        return self.convert_to_euro_odds(odds)

    def get_event_start_date(self, odds: Odds) -> str:
        return odds.event.event_date

    def convert_to_euro_odds(self, odds):
        euro_odds = math.floor((1+(1/abs(odds)))*100)/100 if odds < 0 else math.floor((1+odds)*100)/100
        return euro_odds


class WinnerMarketWithNotSettledEventAPI(generics.ListAPIView):
    authentication_classes = (EsportsAuthentication, PartnerAuthentication)
    serializer_class = WinnerMarketWithNotSettledEventSerializer
    pagination_class = SmallResultsSetPagination

    def get_queryset(self):
        queryset = Odds.objects.exclude(
            settlement_status='settled'
        ).filter(
            market_type_name='WINNER',
            market_option='match',
            event__event_date__gte=datetime(2018, 10, 20),
            event__status=True,
            status='open',
        ).order_by('event__event_date')

        event_name = self.request.query_params.get('event_name')
        if event_name:
            queryset = queryset.filter(
                event__name__icontains=event_name
            )

        return queryset
