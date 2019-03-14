"""esports URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/2.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf.urls import url
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import path, include
from rest_framework import routers
from game.views import game, game_api
from competition.views import participant, competition, event, competition_api
from bet.views import bet, bet_api
from gameclient import views as gameclient
from market.views import market, market_api
from market.views.winner import WinnerMarketWithNotSettledEventAPI
from role import views as role
from partner import views as partner
from report import views as report
from report.views.v2 import wager_enquiry as wager_enquiry
from wallet import views as wallet
from transaction import views as transaction
from gcapi import views as gcapi
from cass import views as cass
from spi import views as spi
from analysis import views as analysis
# from esports.views import APIRoot
from esports.router import OrderedDefaultRouter

class OptionalSlashRouter(routers.DefaultRouter):

    def __init__(self):
        super(routers.DefaultRouter, self).__init__()
        self.trailing_slash = '/?'

# router = routers.DefaultRouter()
router = OrderedDefaultRouter()
router.register(r'game', game_api.GameViewSet,'game')
router.register(r'game-profile', game_api.GameProfileViewSet,'game-profile')
router.register(r'game-ads', game_api.GameAdsViewSet,'game-ads')
router.register(r'game-bet-type', bet_api.GameBetTypeViewSet,'game-bet-type')
router.register(r'authentication', role.AuthUserViewSet,'authentication')
router.register(r'general-setting', game_api.GameSettingsViewSet,'general-setting')
# router.register(r'general-setting', game_api.GameSettingsViewSet,'general-setting')
router.register(r'competition', competition_api.CompetitionViewSet,'competition')
router.register(r'competition-unsettled', competition_api.CompetitionUnsettledViewSet,'competition-unsettled')
router.register(r'participant', competition_api.ParticipantViewSet,'participant')
router.register(r'event', competition_api.EventViewSet,'event')
router.register(r'ticket-checker', competition_api.TicketCheckerViewSet,'ticket-checker')
router.register(r'bettype', bet_api.BetTypeViewSet,'bettype')
router.register(r'bet-selection', bet_api.BetSelectionViewSet,'bet-selection')
router.register(r'bet-outcome', bet_api.BetOutcomeViewSet,'bet-outcome')
router.register(r'markettype', market_api.MarketTypeViewSet,'markettype')
router.register(r'market-profile', market_api.MarketProfileSettingViewSet,'market-profile')
router.register(r'market-straight', market_api.MarketStraightViewSet,'market-straight')
router.register(r'market-live', market_api.MarketLiveViewSet,'market-live')
router.register(r'market-keep', market_api.MarketKeepViewSet,'market-keep')
router.register(r'market-odds', market_api.MarketOddsViewSet,'market-odds')
router.register(r'event-odds', market_api.EventOddsViewSet,'event-odds')
router.register(r'odds', competition_api.OddsViewSet,'odds')
router.register(r'resulting', competition_api.EventResultingViewSet,'event-result')

router.register(r'user', role.UserViewSet,'user')
router.register(r'user-pw', role.UserPasswordViewSet,'user-pw')
router.register(r'role', role.GroupViewSet,'role')
router.register(r'partner', partner.PartnerViewSet,'partner')
router.register(r'partner-account', partner.PartnerAccountViewSet,'account')
router.register(r'v2/partner-account', partner.PartnerAccountV2ViewSet,'partner-account-v2')
router.register(r'partner-account-setting', partner.PartnerAccountSettingViewSet,'partner-account-setting')
router.register(r'partner-token', partner.PartnerTokenViewSet,'partner-token')
router.register(r'member', partner.MemberAccountViewSet,'member')
router.register(r'token', partner.GameTokenViewSet,'token')
router.register(r'notifications', partner.NotificationsViewSet,'notifications')
router.register(r'member-online', partner.MemberOnlineViewSet,'member-online')
router.register(r'account-category', partner.AccountCategoryViewSet,'account-category')
router.register(r'partner-account-balance', wallet.PartnerAccountBalanceViewSet,'partner-account-balance')
router.register(r'negative-account-balance', wallet.NegativeAccountBalanceViewSet,'negative-account-balance')
router.register(r'wrong-payout', wallet.WrongPayoutViewSet,'wrong-payout')
router.register(r'bets', cass.BetsViewSet, 'bets')
router.register(r'cancelled-bets', cass.CancelledBetsViewSet,'cancelled-bets')

router.register(r'bet-settlement', partner.BetSettlement,'bets-settlement')
router.register(r'market-settlement', partner.MarketSettlementViewSet,'market-settlement')
router.register(r'result-processing', competition_api.ResultProcessingViewSet,'result-processing')
router.register(r'wager-report', report.WagerReportViewSet,'wager-report')
router.register(r'wager-report-transaction', report.WagerEnquiryViewSet,'wager-report-transaction')
router.register(r'wager-enquiry', wager_enquiry.WagerEnquiryV2ViewSet,'wager-enquiry')
router.register(r'v2/wager-enquiry', wager_enquiry.WagerEnquiryV2ViewSet,'wager-enquiry-v2')
router.register(r'ip-report', report.IPReportViewSet, 'ip-report')

router.register(r'audit-logs', role.AuditLogsViewSet,'audit-logs')
router.register(r'market-odd-logs', cass.MarketOddsLogsViewSet,'market-odd-logs')
router.register(r'transaction', transaction.TransactionViewSet,'transaction')
router.register(r'balance', transaction.BalanceViewSet,'balance')
router.register(r'transfer-search', transaction.TransferSearchViewSet,'transfer-search')
router.register(r'transfer-status', transaction.TransferStatusViewSet,'transfer-status')
router.register(r'cash-log', transaction.CashLogViewSet,'cash-log')

router.register(r'game-client/features', gcapi.FeaturedEventViewSet,'gc-features')
router.register(r'game-client/upcoming-event', gcapi.UpcomingEventViewSet,'gc-upcoming-event')
router.register(r'game-client/upcoming-matches', gcapi.UpcomingMatchesViewSet,'gc-upcoming-matches')
router.register(r'game-client/live-stream', gcapi.LiveEventViewSet,'gc-live-stream')
router.register(r'game-client/live-stream-checker', gcapi.LiveCheckerViewSet,'gc-live-stream-checker')
router.register(r'game-client/event', gcapi.EventViewSet,'gc-event')
router.register(r'game-client/v2/event', gcapi.EventV2ViewSet,'gc-event-v2')
router.register(r'game-client/result', gcapi.ResultEventViewSet,'gc-result')
router.register(r'game-client/v2/result', gcapi.ResultEventV2ViewSet,'gc-result-v2')
router.register(r'game-client/games', gcapi.GameViewSet,'gc-games')
router.register(r'game-client/v2/games', gcapi.GameV2ViewSet,'gc-games-v2')
router.register(r'game-client/ads', gcapi.GameAdsViewSet,'gc-ads')
router.register(r'game-client/member-current', gcapi.MemberCurrentViewSet,'gc-member-current')
router.register(r'game-client/transaction', gcapi.GCTransactionViewSet,'gc-transaction')
router.register(r'game-client/v2/transaction', gcapi.v2.TransactionViewSet,'gc-transaction-v2')
router.register(r'game-client/wallet', transaction.GCBalanceViewSet,'gc-wallet')
router.register(r'game-client/bet-placement', cass.BetPlacementViewSet,'bet-bet-placement')
router.register(r'game-client/v2/bet-placement', cass.v2.BetPlacementViewSet,'bet-bet-placement-v2')
router.register(r'game-client/combo-placement', cass.ComboBetsViewSet,'combo-placement')
router.register(
    r'game-client/v3/bet-placement',
    cass.v3.BetPlacementViewSet,
    'bet-bet-placement-v3'
)
router.register(
    r'game-client/v3/combo-placement',
    cass.v3.ComboBetsViewSet,
    'combo-placement-v3'
)
router.register(r'combo-bets-checker', cass.ComboBetsCheckerViewSet,'combo-bets-checker')
router.register(r'game-client/member', partner.MemberAccountViewSet,'gc-member')
router.register(r'game-client/game-launch', gcapi.GameLaunchViewSet,'game-launch')
router.register(r'game-client/v2/game-launch', gcapi.GameLaunchV2ViewSet,'game-launch2')
router.register(r'game-client/bet-amount', gcapi.BetAmountViewSet,'gc-bet-amount')
router.register(r'game-client/notifications', gcapi.GCNotificationsViewSet,'gc-notifications')
router.register(r'game-client/favourite', gcapi.GCFavouriteViewSet,'gc-favourite')

router.register(r'spi/transfer-status', spi.SPITransferStatusViewSet,'spi-transfer-status')
router.register(r'spi/partner-account-freeze', spi.FreezePartnerAccountViewSet,'partner-account-freeze')
router.register(r'spi/partner-account-logout', spi.LogoutPartnerAccountViewSet,'partner-account-logout')
router.register(r'spi/bet-transaction', spi.SPIBetTransactionViewSet,'bet-transaction')

router.register(r'token/validate', partner.TokenValidateViewSet,'token-validate')
router.register(r'analysis', analysis.ScorelineAnalysisViewSet,'scoreline-analysis')

urlpatterns = [
    path('admin/', admin.site.urls),
    url(r'^api/setting-update/$', game_api.GameSettingUpdate.as_view()),
    url(r'^api-auth/', include('rest_framework.urls', namespace='rest_framework')),
    # url(r'^api/$', APIRoot.as_view()),
    url(r'^api/thirdparty/winner_odds/$', WinnerMarketWithNotSettledEventAPI.as_view()),
    url(r'^api/', include(router.urls)),

    # url(r'^$', game.dashboard, name='dashboard'),
    url(r'^gameclient/$', gameclient.games, name='game-view'),
    url(r'^gameclient/event/(?P<id>[0-9]+)$', gameclient.events, name='event-view'),
    url(r'^gameclient/event/detail/(?P<id>[0-9]+)$', gameclient.event_detail, name='event-detail'),
    url(r'^gameclient/place-bet$', gameclient.place_bet, name='place-bet'),

    url(r'^', include('esports_app.urls')),
]+static(settings.MEDIA_URL,document_root=settings.MEDIA_ROOT)
