from typing import Optional

from django.contrib.auth.models import User
from rest_framework.test import APIClient


def create_user(
        username: str,
        password: str,
        email: Optional[str] = None,
        is_superuser: bool = False
) -> User:
    user = User.objects.create_user(username, email, password)
    user.is_superuser = user.is_staff = is_superuser
    user.save()
    return user


def create_superuser_session_client() -> APIClient:
    username = 'test123superuser'
    password = 'test123superpass'

    create_user(username, password, is_superuser=True)

    client = APIClient()
    client.login(username=username, password=password)
    return client
