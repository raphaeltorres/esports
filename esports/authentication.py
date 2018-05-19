from django.contrib.auth.models import User
from rest_framework.authtoken.models import Token
from rest_framework import authentication, exceptions 
from django.core.exceptions import ObjectDoesNotExist
from datetime import datetime
import time

class EsportsAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        token = request.META.get('HTTP_AUTHORIZATION')
        
        if not token:
        	return None

        token_clean = token.replace(" ", "")

        try:
        	user = User.objects.get(auth_token=token_clean.replace("Token",""))
        	expiry = user.auth_token.token_expiry.latest().expiry_date.strftime("%Y%m%d%H%M%S")
        	now = datetime.now().strftime("%Y%m%d%H%M%S")
        	if now > expiry:
        		raise exceptions.AuthenticationFailed({'error' : 'Session is has been expired. Please login again.'})
        	return (user, None)

        except ObjectDoesNotExist:
        	raise exceptions.AuthenticationFailed({'error':'Invalid session token.'})