from rest_framework import generics, serializers

from competition.models import Odds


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
        fields = []

    def get_competition_name(self, odds: Odds) -> str:
        return odds.event.competition.name

    def get_event_name(self, odds: Odds) -> str:
        return odds.event.name

    def get_home_participant_name(self, odds: Odds) -> str:
        return odds.event.home_participant.name

    def get_away_participant_name(self, odds: Odds) -> str:
        return odds.event.away_participant.name

    def get_home_odds(self, odds: Odds) -> str:
        return odds.odds.get('home', 0)

    def get_away_odds(self, odds: Odds) -> str:
        return odds.odds.get('away', 0)

    def get_event_start_date(self, odds: Odds) -> str:
        return odds.event.event_date


class WinnerMarketWithNotSettledEventAPI(generics.ListAPIView):
    queryset = Odds.objects.exclude(
        settment_status='settled'
    ).filter(
        market_type_short_name='WINNER'
    )
    serializer_class = WinnerMarketWithNotSettledEventSerializer

