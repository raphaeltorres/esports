from django.conf.urls import url, include
from rest_framework_swagger.views import get_swagger_view

schema_view = get_swagger_view(title='Pastebin API')


urlpatterns = [
    url(r'v1/', include('esports_app.api.v1.urls')),
    url(r'v1/docs$', schema_view),
]

