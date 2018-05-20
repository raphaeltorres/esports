from django.contrib.auth.models import User
from rest_framework.authtoken.models import Token
from rest_framework import authentication, exceptions 
from django.core.exceptions import ObjectDoesNotExist
from partner.models import TokenExpiry
import time, datetime

class EsportsAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        token = request.META.get('HTTP_AUTHORIZATION')
        
        if not token:
        	return None

        token_clean = token.replace(" ", "")
        expiry_date = datetime.datetime.now() + datetime.timedelta(minutes=30)

        try:
            user = User.objects.get(auth_token=token_clean.replace("Token",""))
            if(user.is_superuser is False):
                expiry = user.auth_token.token_expiry.latest().expiry_date.strftime("%Y%m%d%H%M%S")
                now = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
                if now > expiry:
                    raise exceptions.AuthenticationFailed({'error' : 'Session is has been expired.'})
                token_expiry = TokenExpiry.objects.get(pk=user.auth_token.token_expiry.latest().id)
                token_expiry.expiry_date = expiry_date
                token_expiry.save()
        except ObjectDoesNotExist:
        	raise exceptions.AuthenticationFailed({'error':'Invalid session token.'})

        return (user, None)