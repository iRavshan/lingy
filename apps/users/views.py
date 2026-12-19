from django.contrib.auth.decorators import login_required
from django.contrib.auth import logout, login, authenticate
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import JsonResponse
from django.conf import settings
from django.utils.http import url_has_allowed_host_and_scheme
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST
from .models import UserProfile
from .turnstile import verify_turnstile
import json


def get_client_ip(request):
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


PASSWORD_ERRORS_UZ = {
    'password_too_short': "Parol kamida 8 ta belgidan iborat bölişi kerak.",
    'password_too_common': "Bu parol juda oddiy — boşqasini tanlang.",
    'password_entirely_numeric': "Parol faqat raqamlardan iborat bölmasligi kerak.",
    'password_too_similar': "Parol ismingiz yoki poçtangizga juda öxşaş.",
}


def _safe_next(request):
    next_url = request.POST.get('next') or request.GET.get('next')
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return next_url
    return None


def _auth_context(request, **extra):
    return {
        'TURNSTILE_SITE_KEY': settings.TURNSTILE_SITE_KEY,
        'GOOGLE_CLIENT_ID': settings.GOOGLE_WEB_CLIENT_ID,
        'TELEGRAM_BOT_ID': settings.TELEGRAM_BOT_ID,
        'next': _safe_next(request) or '',
        **extra,
    }


def _social_login(request, verify, login_with):
    """Shared JSON endpoint body for the Google / Telegram buttons on the login pages."""
    from apps.api.social import SocialAuthError

    try:
        payload = json.loads(request.body or b'{}')
        if not isinstance(payload, dict):
            raise ValueError
    except ValueError:
        return JsonResponse({'detail': "Sörov notöğri."}, status=400)

    next_url = payload.pop('next', None)
    link_to = request.user if request.user.is_authenticated else None
    try:
        user, created = login_with(verify(payload), link_to=link_to)
    except SocialAuthError as exc:
        return JsonResponse({'detail': str(exc)}, status=400)
    if not user.is_active:
        return JsonResponse({'detail': "Akkaunt bloklangan."}, status=403)

    login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    profile, _ = UserProfile.objects.get_or_create(user=user)
    if created or not profile.onboarding_completed:
        target = reverse('welcome')
    elif next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        target = next_url
    else:
        target = reverse('path')
    return JsonResponse({'redirect': target, 'created': created})


@require_POST
def google_auth_view(request):
    from apps.api.social import login_with_google, verify_google_id_token

    return _social_login(
        request,
        lambda data: verify_google_id_token(str(data.get('credential', ''))),
        login_with_google,
    )


@require_POST
def telegram_auth_view(request):
    from apps.api.social import login_with_telegram, verify_telegram_login

    return _social_login(request, verify_telegram_login, login_with_telegram)


def login_view(request):
    if request.user.is_authenticated:
        return redirect('path')

    if request.method == 'POST':
        email = (request.POST.get('email') or '').strip().lower()
        password = request.POST.get('password') or ''

        # Verify Turnstile
        turnstile_token = request.POST.get('cf-turnstile-response', '')
        if not verify_turnstile(turnstile_token, get_client_ip(request)):
            messages.error(request, "Xavfsizlik tekşiruvi muvaffaqiyatsiz. Qaytadan urinib köring.")
            return render(request, 'users/auth/login.html', _auth_context(request, email=email))

        # In our signup, we set username = email (older accounts may differ in letter case)
        existing = User.objects.filter(username__iexact=email).only('username').first()
        user = authenticate(request, username=existing.username if existing else email, password=password)
        if user is not None:
            login(request, user)
            return redirect(_safe_next(request) or 'path')
        messages.error(request, "Elektron poçta yoki parol notöğri kiritildi.")
        return render(request, 'users/auth/login.html', _auth_context(request, email=email))

    return render(request, 'users/auth/login.html', _auth_context(request))


def signup_view(request):
    if request.user.is_authenticated:
        return redirect('path')

    form_ctx = {}

    if request.method == 'POST':
        full_name = (request.POST.get('full_name') or '').strip()
        email = (request.POST.get('email') or '').strip().lower()
        password = request.POST.get('password') or ''
        form_ctx = {'full_name': full_name, 'email': email}

        # Verify Turnstile
        turnstile_token = request.POST.get('cf-turnstile-response', '')
        if not verify_turnstile(turnstile_token, get_client_ip(request)):
            messages.error(request, "Xavfsizlik tekşiruvi muvaffaqiyatsiz. Qaytadan urinib köring.")
            return render(request, 'users/auth/register.html', _auth_context(request, **form_ctx))

        error = None
        if not full_name or not email or not password:
            error = "Iltimos, barça maydonlarni töldiring."
        else:
            try:
                validate_email(email)
            except ValidationError:
                error = "Elektron poçta manzili notöğri."
        if not error and (User.objects.filter(email__iexact=email).exists()
                          or User.objects.filter(username__iexact=email).exists()):
            error = "Uşbu elektron poçta röyxatdan ötgan."
        if not error:
            try:
                validate_password(password, user=User(username=email, email=email, first_name=full_name))
            except ValidationError as exc:
                error = ' '.join(
                    PASSWORD_ERRORS_UZ.get(e.code, msg) for e, msg in zip(exc.error_list, exc.messages)
                )

        if error:
            messages.error(request, error)
        else:
            # Setting username = email
            user = User.objects.create_user(username=email, email=email, password=password)

            # Optionally split full name
            parts = full_name.split(' ', 1)
            user.first_name = parts[0]
            if len(parts) > 1:
                user.last_name = parts[1]
            user.save()

            # Create user profile
            UserProfile.objects.create(user=user)

            # Log user in directly
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            return redirect('welcome')

    return render(request, 'users/auth/register.html', _auth_context(request, **form_ctx))


@login_required
def welcome_view(request):
    profile, created = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        try:
            data = json.loads(request.body or b'{}')
            if not isinstance(data, dict):
                raise ValueError('JSON object expected')
            valid = {
                'purpose': dict(UserProfile.PURPOSE_CHOICES),
                'level': dict(UserProfile.LEVEL_CHOICES),
                'goal': dict(UserProfile.GOAL_CHOICES),
            }
            for key, choices in valid.items():
                if data.get(key) and data[key] not in choices:
                    return JsonResponse({'status': 'error', 'field': key}, status=400)
            if data.get('purpose'):
                profile.purpose = data['purpose']
            if data.get('level'):
                profile.level = data['level']
            if data.get('goal'):
                profile.daily_goal = data['goal']
            profile.onboarding_completed = True
            profile.save()
            return JsonResponse({'status': 'ok'})
        except (ValueError, TypeError):
            return JsonResponse({'status': 'error'}, status=400)

    # If onboarding already done, go to path
    if profile.onboarding_completed:
        return redirect('path')

    return render(request, 'users/welcome.html')


@require_http_methods(['GET', 'POST'])
def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def settings_view(request):
    return render(request, 'users/settings.html')


@login_required
def profile_view(request):
    from apps.learn.models import Lesson, LessonCompletion

    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    completions = LessonCompletion.objects.filter(user=request.user)
    total = Lesson.objects.count()
    done = completions.count()
    return render(request, 'users/profile.html', {
        'profile': profile,
        'lessons_done': done,
        'lessons_total': total,
        'first_completion': completions.order_by('completed_at').first(),
        'course_finished': total > 0 and done >= total,
    })
