from django.contrib.auth.decorators import login_required
from django.contrib.auth import logout, login, authenticate, update_session_auth_hash
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import JsonResponse
from django.conf import settings
from django.utils.http import url_has_allowed_host_and_scheme
from urllib.parse import urlencode
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST
from .avatars import AVATARS, STATUSES, STATUS_LABELS, avatar_key, avatar_url, status_url, user_look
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


# The three questions asked before signing up. Answers wait in the session until the account exists.
ONBOARDING_SESSION_KEY = 'onboarding'
ONBOARDING_ICONS = {
    'deaf_family': '👨‍👩‍👧', 'professional': '💼', 'curiosity': '💡', 'student': '🎓', 'community': '🤝',
    'beginner': '🌱', 'basic': '✋', 'intermediate': '🚀',
    'casual': '☕', 'regular': '📚', 'serious': '🔥',
}
ONBOARDING_FIELDS = {
    'purpose': UserProfile.PURPOSE_CHOICES,
    'level': UserProfile.LEVEL_CHOICES,
    'daily_goal': UserProfile.GOAL_CHOICES,
}


def _apply_onboarding(request, profile):
    """Copy the answers given before signup to a new profile. True if there were any."""
    answers = request.session.pop(ONBOARDING_SESSION_KEY, None)
    if not isinstance(answers, dict):
        return False
    for field, choices in ONBOARDING_FIELDS.items():
        if answers.get(field) in dict(choices):
            setattr(profile, field, answers[field])
    profile.onboarding_completed = True
    profile.save()
    return True


def _with_next(request, url_name):
    url = reverse(url_name)
    next_url = _safe_next(request)
    return f"{url}?{urlencode({'next': next_url})}" if next_url else url


def onboarding_view(request):
    """Three questions before the signup form: why, how well, and how long a day."""
    if request.user.is_authenticated:
        return redirect('path')

    from apps.api.progress import DAILY_TARGET

    if request.method == 'POST':
        answers = {field: request.POST.get(field, '') for field in ONBOARDING_FIELDS}
        if all(answers[field] in dict(choices) for field, choices in ONBOARDING_FIELDS.items()):
            request.session[ONBOARDING_SESSION_KEY] = answers
            # Try the course first; signing up (to keep the progress) comes later
            return redirect(_safe_next(request) or 'path')
        messages.error(request, "Iltimos, har bir savolga javob bering.")

    def options(field):
        return [
            {'value': value, 'label': label, 'icon': ONBOARDING_ICONS.get(value, ''),
             'target': DAILY_TARGET.get(value) if field == 'daily_goal' else None}
            for value, label in ONBOARDING_FIELDS[field]
        ]

    saved = request.session.get(ONBOARDING_SESSION_KEY) or {}
    return render(request, 'users/auth/onboarding.html', {
        'purpose_options': options('purpose'),
        'level_options': options('level'),
        'goal_options': options('daily_goal'),
        'saved': saved if isinstance(saved, dict) else {},
        'next': _safe_next(request) or '',
    })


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
    if created:
        _apply_onboarding(request, profile)  # answered on the signup page's questions
    if not profile.onboarding_completed:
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
    # The questions come first
    if ONBOARDING_SESSION_KEY not in request.session:
        return redirect(_with_next(request, 'onboarding'))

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

            # Create user profile with the answers to the questions asked before this form
            profile = UserProfile.objects.create(user=user)
            answered = _apply_onboarding(request, profile)

            # Log user in directly
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            if not answered:
                return redirect('welcome')
            return redirect(_safe_next(request) or 'path')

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


def _password_errors(password, user):
    try:
        validate_password(password, user=user)
    except ValidationError as exc:
        return [PASSWORD_ERRORS_UZ.get(e.code, msg) for e, msg in zip(exc.error_list, exc.messages)]
    return []


def _save_profile(request, user, profile):
    """Name, email and daily goal. Returns a dict of field errors."""
    full_name = ' '.join((request.POST.get('full_name') or '').split())
    email = (request.POST.get('email') or '').strip().lower()
    goal = request.POST.get('daily_goal') or ''
    avatar = request.POST.get('avatar') or ''
    status = request.POST.get('status')  # '' = no status; None = field not sent
    errors = {}

    if not full_name:
        errors['full_name'] = "Ismingizni kiriting."
    elif len(full_name) > 150:
        errors['full_name'] = "Ism juda uzun."
    if email or user.email:  # Telegram accounts may have no email yet
        try:
            validate_email(email)
        except ValidationError:
            errors['email'] = "Elektron poçta manzili notöğri."
    email_changed = email != (user.email or '').lower()
    if 'email' not in errors and email_changed:
        taken = User.objects.exclude(pk=user.pk).filter(email__iexact=email).exists() \
            or User.objects.exclude(pk=user.pk).filter(username__iexact=email).exists()
        if taken:
            errors['email'] = "Bu elektron poçta boşqa akkauntga tegişli."
        elif user.has_usable_password() and not user.check_password(request.POST.get('current_password') or ''):
            # The email is the login, so changing it needs the password
            errors['current_password'] = "Poçtani özgartiriş uçun joriy parolni kiriting."
    if goal and goal not in dict(UserProfile.GOAL_CHOICES):
        errors['daily_goal'] = "Notöğri tanlov."
    if avatar and avatar not in AVATARS:
        errors['avatar'] = "Notöğri tanlov."
    if status and status not in STATUS_LABELS:
        errors['status'] = "Notöğri tanlov."
    if errors:
        return errors

    first, _, last = full_name.partition(' ')
    user.first_name, user.last_name = first, last
    if email_changed:
        username = (user.username or '').lower()
        if username == (user.email or '').lower() or '@' not in username:
            # People sign in with the email (username = email); Telegram ids are replaced too
            user.username = email
        user.email = email
    user.save()
    fields = []
    if goal:
        profile.daily_goal = goal
        fields.append('daily_goal')
    if avatar:
        profile.avatar = avatar
        fields.append('avatar')
    if status is not None:
        profile.status = status
        fields.append('status')
    if fields:
        profile.save(update_fields=fields)
    return {}


def _save_password(request, user):
    current = request.POST.get('current_password') or ''
    new = request.POST.get('new_password') or ''
    errors = {}
    if user.has_usable_password() and not user.check_password(current):
        errors['current_password'] = "Joriy parol notöğri."
    if not user.email:
        errors['new_password'] = "Avval yuqorida elektron poçtangizni saqlang: parol bilan poçta orqali kirasiz."
    elif not new:
        errors['new_password'] = "Yangi parolni kiriting."
    elif new != (request.POST.get('new_password2') or ''):
        errors['new_password2'] = "Parollar bir xil emas."
    else:
        problems = _password_errors(new, user)
        if problems:
            errors['new_password'] = ' '.join(problems)
    if errors:
        return errors
    user.set_password(new)
    user.save(update_fields=['password'])
    update_session_auth_hash(request, user)  # stay signed in on this device
    return {}


@login_required
@require_http_methods(['GET', 'POST'])
def settings_view(request):
    user = request.user
    profile, _ = UserProfile.objects.get_or_create(user=user)
    errors, form = {}, request.POST.get('form')

    if request.method == 'POST':
        if form == 'profile':
            errors = _save_profile(request, user, profile)
            if not errors:
                messages.success(request, "Ma'lumotlar saqlandi.")
                return redirect('settings')
        elif form == 'password':
            had_password = user.has_usable_password()
            errors = _save_password(request, user)
            if not errors:
                messages.success(request, "Parol özgartirildi." if had_password else "Parol örnatildi. Endi poçta va parol bilan ham kira olasiz.")
                return redirect('settings')
        elif form == 'delete':
            if user.has_usable_password() and not user.check_password(request.POST.get('password') or ''):
                errors = {'delete_password': "Parol notöğri."}
            elif not request.POST.get('confirm'):
                errors = {'delete_confirm': "Öçirişni tasdiqlang."}
            else:
                logout(request)
                user.delete()
                return redirect('home')

    from apps.api.progress import DAILY_TARGET, DEFAULT_DAILY_TARGET
    # "Kuniga 15 daqiqa — muntazam" → "15 daqiqa"
    goals = [(value, label.removeprefix('Kuniga ').split(' — ')[0], DAILY_TARGET[value])
             for value, label in UserProfile.GOAL_CHOICES]
    return render(request, 'users/settings.html', {
        'errors': errors,
        'form': form,
        # After an error, keep what was typed
        'full_name': request.POST.get('full_name', user.get_full_name()) if form == 'profile' else user.get_full_name(),
        'email': request.POST.get('email', user.email) if form == 'profile' else user.email,
        'daily_goal': (request.POST.get('daily_goal') if form == 'profile' else None) or profile.daily_goal or 'regular',
        'goals': goals,
        'avatars': [(key, avatar_url(key)) for key in AVATARS],
        'avatar': (request.POST.get('avatar') if form == 'profile' else None) or avatar_key(user, profile),
        'statuses': [(key, label, status_url(key)) for key, label in STATUSES],
        'status': request.POST.get('status', profile.status) if form == 'profile' else profile.status,
        'default_target': DEFAULT_DAILY_TARGET,
        'has_password': user.has_usable_password(),
    })


@login_required
def profile_view(request):
    from apps.learn.models import Lesson, LessonCompletion

    from .achievements import achievements_for, closest

    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    items = achievements_for(request.user, profile)
    return render(request, 'users/profile.html', {
        'profile': profile,
        'look': user_look(request.user, profile),
        'lessons_done': LessonCompletion.objects.filter(user=request.user).count(),
        'lessons_total': Lesson.objects.count(),
        'achievements': closest(items),
        'earned_count': sum(a['earned'] for a in items),
        'achievement_total': len(items),
    })


@login_required
def achievements_view(request):
    from .achievements import achievements_for

    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    items = achievements_for(request.user, profile)
    return render(request, 'users/achievements.html', {
        'achievements': items,
        'earned_count': sum(a['earned'] for a in items),
        'achievement_total': len(items),
    })
