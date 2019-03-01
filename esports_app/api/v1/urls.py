from rest_framework import routers

from .data_source.views import ProcessDataSourceViewSet
from .odds_comparison.views import OddsComparisonSourceViewSet

router = routers.SimpleRouter()
router.register(
    r'data-source',
    ProcessDataSourceViewSet,
    base_name='process_data_source'
)
router.register(
    r'odds-comparison-source',
    OddsComparisonSourceViewSet,
    base_name='odds_comparison_source'
)

urlpatterns = router.urls
