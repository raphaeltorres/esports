from django.conf.urls import url, include

urlpatterns = [
    url(r'v1/', include('esports_app.api.v1.urls'))
]

