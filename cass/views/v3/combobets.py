from cass.views import ComboBetsViewSet as ComboBetsViewSetV1
from esports_app.api.commons.view_error_formatter_mixin import (
    ViewErrorFormatterMixin
)


class ComboBetsViewSet(ViewErrorFormatterMixin, ComboBetsViewSetV1):
    pass
