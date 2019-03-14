from cass.views.v2 import BetPlacementViewSet as BetPlacementViewSetV2
from esports_app.api.commons.view_error_formatter_mixin import (
    ViewErrorFormatterMixin
)


class BetPlacementViewSet(ViewErrorFormatterMixin, BetPlacementViewSetV2):
    pass
