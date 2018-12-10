from django.contrib.auth.models import User
from rest_framework.authtoken.models import Token
from rest_framework import authentication, exceptions
from django.core.exceptions import ObjectDoesNotExist
from partner.models import TokenExpiry
import time, datetime, re
from rest_framework.exceptions import ParseError, NotAuthenticated
from django.contrib.auth.models import AnonymousUser
from partner.models import Partner,PartnerAccount

class EsportsAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        token = request.META.get('HTTP_AUTHORIZATION')

        if not token:
        	return None

        token_clean = token.replace(" ", "")
        expiry_date = datetime.datetime.now() + datetime.timedelta(hours=24)

        try:
            user = User.objects.get(auth_token=token_clean.replace("Token",""))
            if(user.is_superuser is False):
                expiry = user.auth_token.token_expiry.latest().expiry_date.strftime("%Y%m%d%H%M%S")
                now = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
                if now > expiry:
                    error = {'token' : ['Session has been expired.']}
                    raise ParseError({'detail' :  error })
                token_expiry = TokenExpiry.objects.get(pk=user.auth_token.token_expiry.latest().id)
                token_expiry.expiry_date = expiry_date
                token_expiry.save()
        except ObjectDoesNotExist:
            try:
                partner = PartnerAccount.objects.get(token=token_clean.replace("Token",""))
                return (partner, None)
            except ObjectDoesNotExist:
                error = {'token' : ['Token is invalid.']}
                raise NotAuthenticated({'detail' :  error })
            error = {'token' : ['Invalid session token.']}
            raise ParseError({'detail' :  error })

        return (user, None)

class NoAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        return (AnonymousUser(), None)

class GameTokenAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        token = request.META.get('HTTP_AUTHORIZATION')

        if not token or 'Token' not in token:
            error = {'token' : ['Token must be provided in HTTP_AUTHORIZATION.']}
            raise NotAuthenticated({'detail' :  error })

        token_clean = token.replace(" ", "")

        uuid_patern = re.compile(r'^[\da-f]{8}-([\da-f]{4}-){3}[\da-f]{12}$', re.IGNORECASE)

        if not uuid_patern.match(token_clean.replace("Token","")):
            error = {'token' : ['Token is invalid.']}
            raise NotAuthenticated({'detail' :  error })

        try:
            partner = Partner.objects.get(auth_token=token_clean.replace("Token",""))
        except ObjectDoesNotExist:
            error = {'token' : ['Token is invalid.']}
            raise NotAuthenticated({'detail' :  error })

        return (partner, None)

class PartnerAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        token = request.META.get('HTTP_AUTHORIZATION')

        if not token or 'Token' not in token:
            error = {'token' : ['Token must be provided in HTTP_AUTHORIZATION.']}
            raise NotAuthenticated({'detail' :  error })

        token_clean = token.replace(" ", "")

        uuid_patern = re.compile(r'^[\da-f]{8}-([\da-f]{4}-){3}[\da-f]{12}$', re.IGNORECASE)

        if not uuid_patern.match(token_clean.replace("Token","")):
            error = {'token' : ['Token is invalid.']}
            raise NotAuthenticated({'detail' :  error })

        try:
            partner = PartnerAccount.objects.get(token=token_clean.replace("Token",""))
        except ObjectDoesNotExist:
            error = {'token' : ['Token is invalid.']}
            raise NotAuthenticated({'detail' :  error })

        setattr(partner, 'is_authenticated', True)  # TODO change for an actual property

        return (partner, None)
