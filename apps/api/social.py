"""
Social sign-in for the mobile app: Google (ID token) and Telegram (Login widget data).

Linked accounts are stored in allauth's SocialAccount table, so the website can
reuse them if Google/Telegram login is added there later.
"""
import hashlib
import hmac
import time

import jwt
from allauth.socialaccount.models import SocialAccount
from django.conf import settings
from django.contrib.auth.models import User
from django.db import transaction
from django.utils.crypto import get_random_string

from apps.users.models import UserProfile

GOOGLE_JWKS_URL = 'https://www.googleapis.com/oauth2/v3/certs'
GOOGLE_ISSUERS = ('accounts.google.com', 'https://accounts.google.com')

_jwks_client = None


class SocialAuthError(Exception):
    """Raised with a user-facing (Uzbek) message when verification fails."""


def _google_jwks():
    global _jwks_client
    if _jwks_client is None:
        _jwks_client = jwt.PyJWKClient(GOOGLE_JWKS_URL, cache_keys=True, lifespan=3600)
    return _jwks_client


def verify_google_id_token(id_token):
    client_ids = settings.GOOGLE_CLIENT_IDS
    if not client_ids:
        raise SocialAuthError("Google orqali kirish serverda sozlanmagan.")
    try:
        signing_key = _google_jwks().get_signing_key_from_jwt(id_token)
        claims = jwt.decode(
            id_token, signing_key.key, algorithms=['RS256'],
            audience=client_ids, options={'require': ['exp', 'iat', 'iss', 'sub', 'aud']},
        )
    except jwt.PyJWTError:
        raise SocialAuthError("Google tokeni yaroqsiz yoki muddati o'tgan.")
    if claims.get('iss') not in GOOGLE_ISSUERS:
        raise SocialAuthError("Google tokeni yaroqsiz.")
    if not claims.get('email') or not claims.get('email_verified'):
        raise SocialAuthError("Google akkauntingizdagi email tasdiqlanmagan.")
    return claims


def verify_telegram_login(data):
    """
    Check the Telegram Login widget signature:
    https://core.telegram.org/widgets/login#checking-authorization
    """
    bot_token = settings.TELEGRAM_BOT_TOKEN
    if not bot_token:
        raise SocialAuthError("Telegram orqali kirish serverda sozlanmagan.")

    fields = {k: str(v) for k, v in data.items() if k != 'hash' and v not in (None, '')}
    check_string = '\n'.join(f'{k}={fields[k]}' for k in sorted(fields))
    secret = hashlib.sha256(bot_token.encode()).digest()
    expected = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, str(data.get('hash', ''))):
        raise SocialAuthError("Telegram ma'lumotlari imzosi noto'g'ri.")

    try:
        auth_date = int(data['auth_date'])
    except (KeyError, TypeError, ValueError):
        raise SocialAuthError("Telegram ma'lumotlari to'liq emas.")
    if time.time() - auth_date > settings.TELEGRAM_AUTH_MAX_AGE:
        raise SocialAuthError("Telegram orqali kirish muddati o'tgan. Qaytadan urinib ko'ring.")
    return data


def _new_user(username, email='', first_name='', last_name=''):
    base = username[:140]
    candidate = base
    while User.objects.filter(username__iexact=candidate).exists():
        candidate = f"{base}_{get_random_string(4).lower()}"
    user = User.objects.create_user(
        username=candidate, email=email, first_name=first_name[:150], last_name=last_name[:150],
    )
    user.set_unusable_password()
    user.save(update_fields=['password'])
    UserProfile.objects.get_or_create(user=user)
    return user


def _existing_account(provider, uid, data, link_to):
    """Return the user already linked to this provider account, or None.

    With `link_to` (a signed-in user) the provider account is attached to that user;
    it must not already belong to someone else.
    """
    account = SocialAccount.objects.select_related('user').filter(provider=provider, uid=uid).first()
    if account:
        if link_to is not None and account.user_id != link_to.pk:
            raise SocialAuthError("Bu akkaunt boshqa foydalanuvchiga ulangan.")
        account.extra_data = data
        account.save(update_fields=['extra_data'])
        return account.user
    if link_to is not None:
        if SocialAccount.objects.filter(user=link_to, provider=provider).exists():
            raise SocialAuthError("Sizning profilingizga bu xizmatning boshqa akkaunti allaqachon ulangan.")
        SocialAccount.objects.create(user=link_to, provider=provider, uid=uid, extra_data=data)
        return link_to
    return None


@transaction.atomic
def login_with_google(claims, link_to=None):
    """Return (user, created). Links to an existing account with the same verified email."""
    uid = claims['sub']
    user = _existing_account('google', uid, claims, link_to)
    if user:
        return user, False

    email = claims['email'].strip().lower()
    user = User.objects.filter(email__iexact=email).first() or User.objects.filter(username__iexact=email).first()
    created = user is None
    if created:
        user = _new_user(email, email=email,
                         first_name=claims.get('given_name', ''), last_name=claims.get('family_name', ''))
    SocialAccount.objects.create(user=user, provider='google', uid=uid, extra_data=claims)
    return user, created


@transaction.atomic
def login_with_telegram(data, link_to=None):
    """Return (user, created). Telegram gives no email, so the account is keyed by Telegram id."""
    uid = str(data['id'])
    user = _existing_account('telegram', uid, data, link_to)
    if user:
        return user, False

    user = _new_user(f"tg_{uid}", first_name=data.get('first_name', ''), last_name=data.get('last_name', ''))
    SocialAccount.objects.create(user=user, provider='telegram', uid=uid, extra_data=data)
    return user, True
