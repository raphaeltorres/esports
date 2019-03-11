from typing import List
import logging
import threading

from django.db.models import QuerySet
from django.conf import settings
from rest_framework import status, viewsets, mixins
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.request import Request
from rest_framework.response import Response
from odds_spider_bot.crawler import Crawler

from esports_app.models import Config, OddsComparisonSource
from esports_app.tasks import spider_bot_crawl_url
from esports_app.utils import get_odds_spider_bot_config_by_url

from .serializers import (
    OddsComparisonSourceQueryParamsSerializer,
    OddsComparisonSourceSerializer
)


LOGGER = logging.getLogger(__name__)


class StandardResultsSetPagination(PageNumberPagination):
    page_size = 32
    page_size_query_param = 'page_size'
    max_page_size = 1000


def _on_demand_crawl_thread(url: str):
    try:
        config = get_odds_spider_bot_config_by_url(url)
        browser = config['browser']
        use_proxy = config['use_proxy']

        crawler = Crawler(
            settings.SPIDER_BOT_ESPORTS_USERNAME,
            settings.SPIDER_BOT_ESPORTS_PASSWORD,
            settings.SPIDER_BOT_ESPORTS_BASE_API_URL,
            use_proxy=use_proxy,
            proxy=settings.SPIDER_BOT_PROXY,
            browser=browser
        )
        LOGGER.debug("Thread started for %s", url)
        crawler.crawl_single_page(url)
        LOGGER.debug("Thread done for %s", url)
    except Exception:
        LOGGER.exception(
            'Got an error in while trying to crawl '
            '%s from a request',
            url
        )


class OddsComparisonSourceViewSet(
        mixins.ListModelMixin,
        mixins.CreateModelMixin,
        mixins.UpdateModelMixin,
        viewsets.GenericViewSet
):
    permission_classes = (IsAuthenticated, IsAdminUser)
    pagination_class = StandardResultsSetPagination
    serializer_class = OddsComparisonSourceSerializer

    def get_queryset(self) -> QuerySet:
        queryset = OddsComparisonSource.objects.all()

        query_params = OddsComparisonSourceQueryParamsSerializer(
            data=self.request.query_params
        )
        query_params.is_valid(raise_exception=True)

        if 'event_id' in query_params.validated_data:
            queryset = queryset.filter(
                event_id=query_params.validated_data['event_id']
            )
        if 'source_name' in query_params.validated_data:
            queryset = queryset.filter(
                source_name=query_params.validated_data['source_name']
            )
        if 'event_start_date' in query_params.validated_data:
            start_date = query_params.validated_data['event_start_date']
            queryset = queryset.filter(event__event_date__gte=start_date)
        if 'event_end_date' in query_params.validated_data:
            start_date = query_params.validated_data['event_end_date']
            queryset = queryset.filter(event__event_date__lte=start_date)

        if 'source_url' in query_params.validated_data:
            source_url = query_params.validated_data['source_url']
            queryset = queryset.filter(source_url=source_url)

        if 'source_game' in query_params.validated_data:
            queryset = queryset.filter(
                source_game=query_params.validated_data['source_game']
            )

        if 'source_name' in query_params.validated_data:
            queryset = queryset.filter(
                source_name=query_params.validated_data['source_name']
            )

        if 'source_event_date' in query_params.validated_data:
            queryset = queryset.filter(
                source_event_date=query_params.validated_data[
                    'source_event_date'
                ]
            )

        if 'source_participants' in query_params.validated_data:
            for name in query_params.validated_data['source_participants']:
                queryset = queryset.filter(
                    odds_comparison_participants__source_name=name
                )

        self._crawl = query_params.validated_data.get('crawl')
        self._crawl_async = query_params.validated_data.get('crawl_async')

        return queryset

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())

        if self._crawl:
            if queryset.count() > 15:
                LOGGER.warning('Crawling more than 15 source')

            source_url_list = queryset.values_list(
                'odds_comparison_markets__source_url',
                flat=True
            ).distinct()

            if self._crawl_async:
                for url in source_url_list:
                    spider_bot_crawl_url.delay(url)
            else:
                self._crawl_urls(source_url_list)

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def crawl(self, request, pk=None):
        source_url_list = self.get_queryset().filter(pk=pk).values_list(
            'odds_comparison_markets__source_url',
            flat=True
        ).distinct()

        if request.GET.get('async', False):
            for url in source_url_list:
                spider_bot_crawl_url.delay(url)
        else:
            self._crawl_urls(source_url_list)

        serializer = self.get_serializer(self.get_queryset().get(pk=pk))
        return Response(serializer.data)

    def _crawl_urls(self, source_url_list: List[str]) -> None:
        LOGGER.debug(
            'ESPORTS Base API URL: %s, %s, %s',
            settings.SPIDER_BOT_ESPORTS_USERNAME,
            settings.SPIDER_BOT_ESPORTS_PASSWORD,
            settings.SPIDER_BOT_ESPORTS_BASE_API_URL
        )

        thread_list = []
        for url in source_url_list:
            thread = threading.Thread(
                target=_on_demand_crawl_thread, args=(url,)
            )
            thread.start()
            thread_list.append(thread)

        LOGGER.debug('Joining threads now...')
        for thread in thread_list:
            thread.join(timeout=60)
            if thread.isAlive():
                LOGGER.warning('Thread is alive after timeout')
        LOGGER.debug('Threads joined')

