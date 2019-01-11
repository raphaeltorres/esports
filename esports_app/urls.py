from django.conf.urls import url, include

urlpatterns = [
    url(r'api/', include('esports_app.api.urls'))
]

