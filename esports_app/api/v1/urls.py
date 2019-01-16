from rest_framework import routers

from .data_source.views import ProcessDataSourceViewSet

router = routers.SimpleRouter()
router.register(
    r'data-source',
    ProcessDataSourceViewSet,
    base_name='process_data_source'
)

urlpatterns = router.urls
