from django.db import transaction
from django.db.models import Count, F
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.learn.models import Lesson, LessonCompletion, Letter, Topic, Unit, Word
from apps.users.models import UserProfile
from apps.users.streak import MAX_FREEZES, weekly_streak

from . import serializers as s
from .social import SocialAuthError, login_with_google, login_with_telegram, verify_google_id_token, verify_telegram_login
from .progress import (
    award_daily_bonus, build_questions, completed_keys, compute_xp, daily_progress, import_progress,
    lesson_statuses, ordered_lessons,
)
from .hearts import hearts_data, lose_heart
from .translate import translate
from .utils import media_url, normalize_uz


def _profile(user):
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return profile


def _streak_data(user, profile):
    return {
        'current_streak': profile.current_streak,
        'longest_streak': profile.longest_streak,
        'freezes_left': MAX_FREEZES - profile.streak_freezes_used,
        'freezes_total': MAX_FREEZES,
        'week': weekly_streak(user),
    }


# ==========================================================================
# Auth
# ==========================================================================

class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = 'auth'

    @extend_schema(tags=['Auth'], request=s.RegisterSerializer, responses={201: s.AuthResponseSerializer},
                   summary="Röyxatdan ötiş")
    def post(self, request):
        ser = s.RegisterSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = ser.save()
        return Response(
            {'user': s.UserSerializer(user).data, 'tokens': s.tokens_for(user)},
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = 'auth'

    @extend_schema(tags=['Auth'], request=s.LoginSerializer, responses={200: s.AuthResponseSerializer},
                   summary="Tizimga kiriş (email + parol)")
    def post(self, request):
        ser = s.LoginSerializer(data=request.data, context={'request': request})
        ser.is_valid(raise_exception=True)
        user = ser.validated_data['user']
        _profile(user).check_and_update_streak()
        return Response({'user': s.UserSerializer(user).data, 'tokens': s.tokens_for(user)})


class _SocialLoginView(APIView):
    """
    Without a token: sign in (or sign up) with the provider.
    With a Bearer token: link the provider to the signed-in account.
    """
    permission_classes = [AllowAny]
    throttle_scope = 'auth'
    input_serializer = None

    def verify(self, data):
        raise NotImplementedError

    def login(self, payload, link_to):
        raise NotImplementedError

    def post(self, request):
        ser = self.input_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        link_to = request.user if request.user.is_authenticated else None
        try:
            payload = self.verify(ser.validated_data)
            user, created = self.login(payload, link_to)
        except SocialAuthError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        if not user.is_active:
            return Response({'detail': "Akkaunt bloklangan."}, status=status.HTTP_403_FORBIDDEN)
        _profile(user).check_and_update_streak()
        return Response(
            {'user': s.UserSerializer(user).data, 'tokens': s.tokens_for(user), 'created': created},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class GoogleLoginView(_SocialLoginView):
    input_serializer = s.GoogleLoginSerializer

    def verify(self, data):
        return verify_google_id_token(data['id_token'])

    def login(self, claims, link_to):
        return login_with_google(claims, link_to=link_to)

    @extend_schema(tags=['Auth'], request=s.GoogleLoginSerializer,
                   responses={200: s.SocialAuthResponseSerializer, 201: s.SocialAuthResponseSerializer},
                   summary="Google orqali kiriş (token bilan çaqirilsa — profilga ulaş)")
    def post(self, request):
        return super().post(request)


class TelegramLoginView(_SocialLoginView):
    input_serializer = s.TelegramLoginSerializer

    def verify(self, data):
        # The signature covers the raw fields Telegram sent, not our parsed copy
        raw = {k: v for k, v in self.request.data.items()}
        return verify_telegram_login(raw)

    def login(self, data, link_to):
        return login_with_telegram(data, link_to=link_to)

    @extend_schema(tags=['Auth'], request=s.TelegramLoginSerializer,
                   responses={200: s.SocialAuthResponseSerializer, 201: s.SocialAuthResponseSerializer},
                   summary="Telegram orqali kiriş (token bilan çaqirilsa — profilga ulaş)")
    def post(self, request):
        return super().post(request)


class SocialDisconnectView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=['Profil'], request=None, responses={200: s.UserSerializer},
                   summary="Google yoki Telegram'ni profildan uziş")
    def delete(self, request, provider):
        user = request.user
        accounts = user.socialaccount_set.filter(provider=provider)
        if not accounts.exists():
            return Response({'detail': "Bu xizmat profilingizga ulanmagan."}, status=status.HTTP_404_NOT_FOUND)
        other_ways = user.has_usable_password() or user.socialaccount_set.exclude(provider=provider).exists()
        if not other_ways:
            return Response(
                {'detail': "Bu yagona kiriş usulingiz. Avval parol örnating yoki boşqa xizmatni ulang."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        accounts.delete()
        return Response(s.UserSerializer(user).data)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=['Auth'], request=s.RefreshInputSerializer, responses={204: None},
                   summary="Çiqiş (refresh tokenni bekor qiliş)")
    def post(self, request):
        ser = s.RefreshInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            token = RefreshToken(ser.validated_data['refresh'])
            if str(token.get('user_id')) != str(request.user.pk):
                return Response({'detail': "Token boşqa foydalanuvçiga tegişli."}, status=400)
            token.blacklist()
        except TokenError:
            return Response({'detail': "Token yaroqsiz yoki muddati ötgan."}, status=400)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = 'auth'

    @extend_schema(tags=['Auth'], request=s.PasswordChangeSerializer, responses={200: s.TokenPairSerializer},
                   summary="Parolni özgartiriş (boşqa qurilmalardagi sessiyalar yopiladi)")
    def post(self, request):
        ser = s.PasswordChangeSerializer(data=request.data, context={'request': request})
        ser.is_valid(raise_exception=True)
        user = request.user
        user.set_password(ser.validated_data['new_password'])
        user.save(update_fields=['password'])
        # Sign out every other device
        for token in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=token)
        return Response(s.tokens_for(user))


# ==========================================================================
# Profile
# ==========================================================================

class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=['Profil'], responses=s.UserSerializer, summary="Joriy foydalanuvçi")
    def get(self, request):
        _profile(request.user)
        return Response(s.UserSerializer(request.user).data)

    @extend_schema(tags=['Profil'], request=s.ProfileUpdateSerializer, responses=s.UserSerializer,
                   summary="Profil va onboarding javoblarini yangilaş")
    def patch(self, request):
        ser = s.ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        request.user.refresh_from_db()
        return Response(s.UserSerializer(request.user).data)

    @extend_schema(tags=['Profil'], request=s.AccountDeleteSerializer, responses={204: None},
                   summary="Akkauntni butunlay öçiriş (App Store / Google Play talabi)")
    def delete(self, request):
        ser = s.AccountDeleteSerializer(data=request.data, context={'request': request})
        ser.is_valid(raise_exception=True)
        request.user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AchievementsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=['Profil'], responses=s.AchievementSerializer(many=True),
                   summary="Yutuqlar: har biri uçun progress (value / goal)")
    def get(self, request):
        from apps.users.achievements import achievements_for
        items = achievements_for(request.user, _profile(request.user))
        for a in items:
            a['image'] = request.build_absolute_uri(a['image'])
        return Response(s.AchievementSerializer(items, many=True).data)


class OnboardingOptionsView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(tags=['Profil'], responses=s.OnboardingOptionsSerializer,
                   summary="Onboarding savollari uçun variantlar")
    def get(self, request):
        def pack(choices):
            return [{'value': v, 'label': l} for v, l in choices]
        return Response({
            'purpose': pack(UserProfile.PURPOSE_CHOICES),
            'level': pack(UserProfile.LEVEL_CHOICES),
            'daily_goal': pack(UserProfile.GOAL_CHOICES),
        })


class StreakView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=['Profil'], responses=s.StreakSerializer, summary="Streak va joriy hafta")
    def get(self, request):
        return Response(s.StreakSerializer(_streak_data(request.user, _profile(request.user))).data)


class ProgressView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=['Progress'], responses=s.ProgressSerializer, summary="Umumiy progress, kunlik vazifa, streak")
    def get(self, request):
        return Response(self.data(request.user))

    @staticmethod
    def data(user):
        profile = _profile(user)
        lessons = ordered_lessons()
        done = completed_keys(user)
        statuses = lesson_statuses(lessons, done)
        completed = [l.key for l in lessons if l.key in done]
        total = len(lessons)
        return s.ProgressSerializer({
            'total_xp': profile.total_xp,
            'completed_lessons': completed,
            'completed_count': len(completed),
            'total_lessons': total,
            'percent': round(len(completed) * 100 / total) if total else 0,
            'current_lesson': next((k for k, v in statuses.items() if v == 'current'), None),
            'daily': daily_progress(user, profile),
            'streak': _streak_data(user, profile),
            'hearts': hearts_data(profile),
        }).data


class HeartLoseView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=['Progress'], request=None, responses=s.HeartsSerializer,
                   summary="Xato javob: umumiy yuraklardan bittasini oliş")
    def post(self, request):
        with transaction.atomic():
            profile = UserProfile.objects.select_for_update().get_or_create(user=request.user)[0]
            return Response(lose_heart(profile))


class HeartsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=['Progress'], responses=s.HeartsSerializer, summary="Yuraklar soni va keyingisi qaçon")
    def get(self, request):
        return Response(hearts_data(_profile(request.user)))


class ProgressImportView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=['Progress'], request=s.ProgressImportSerializer, responses=s.ProgressSerializer,
                   summary="Mehmon sifatida yiğilgan progressni akkauntga ötkaziş")
    def post(self, request):
        ser = s.ProgressImportSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        with transaction.atomic():
            profile = UserProfile.objects.select_for_update().get_or_create(user=request.user)[0]
            import_progress(request.user, profile, set(data['completed_lessons']), set(data['today']), data['total_xp'])
        return Response(ProgressView.data(request.user))


# ==========================================================================
# Content
# ==========================================================================

class AlphabetView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = s.LetterSerializer
    pagination_class = None
    queryset = Letter.objects.all()

    @extend_schema(tags=['Kontent'], summary="Daktil alifbosi (rasm va video bilan)",
                   parameters=[OpenApiParameter('type', str, enum=['vowel', 'consonant'], required=False)])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        qs = super().get_queryset()
        kind = self.request.query_params.get('type')
        return qs.filter(type=kind) if kind in ('vowel', 'consonant') else qs


class TopicListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = s.TopicSerializer
    pagination_class = None

    def get_queryset(self):
        return Topic.objects.annotate(word_count=Count('words')).filter(word_count__gt=0)

    @extend_schema(tags=['Kontent'], summary="Luğat mavzulari")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class WordListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = s.WordSerializer
    pagination_class = None

    def get_queryset(self):
        qs = Word.objects.select_related('topic')
        topic = self.request.query_params.get('topic')
        if topic:
            qs = qs.filter(topic__slug=topic)
        q = normalize_uz(self.request.query_params.get('search', '')).strip()
        if q:
            qs = qs.filter(word__icontains=q)
        if self.request.query_params.get('has_video') in ('1', 'true'):
            qs = qs.exclude(video='')
        return qs

    @extend_schema(tags=['Kontent'], summary="Luğatdagi sözlar", parameters=[
        OpenApiParameter('topic', str, description="Mavzu slug'i, masalan: ranglar", required=False),
        OpenApiParameter('search', str, description="Söz böyiça qidiruv", required=False),
        OpenApiParameter('has_video', bool, description="Faqat videosi borlar", required=False),
    ])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class WordDetailView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = s.WordSerializer
    queryset = Word.objects.select_related('topic')

    @extend_schema(tags=['Kontent'], summary="Bitta söz")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


# ==========================================================================
# Course & lessons
# ==========================================================================

class CourseView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(tags=['Darslar'], responses=s.CourseSerializer,
                   summary="Örganiş yöli: bölimlar va darslar holati (token bölsa — şaxsiy)")
    def get(self, request):
        lessons = ordered_lessons()
        done = completed_keys(request.user)
        statuses = lesson_statuses(lessons, done)
        total = len(lessons)
        completed = sum(1 for l in lessons if l.key in done)
        context = {'request': request, 'lessons': lessons, 'statuses': statuses}
        return Response({
            'total_lessons': total,
            'completed_lessons': completed,
            'percent': round(completed * 100 / total) if total else 0,
            'current_lesson': next((k for k, v in statuses.items() if v == 'current'), None),
            'units': s.UnitSerializer(Unit.objects.all(), many=True, context=context).data,
        })


class LessonDetailView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(tags=['Darslar'], responses=s.LessonDetailSerializer,
                   summary="Dars ma'lumoti va tasodifiy savollar (har çaqiruvda yangi)")
    def get(self, request, key):
        lesson = get_object_or_404(Lesson, key=key)
        lessons = ordered_lessons()
        statuses = lesson_statuses(lessons, completed_keys(request.user))
        questions = build_questions(lesson)
        for q in questions:
            q['media'] = media_url(request, q['media'])
        return Response({
            'lesson': s.LessonSerializer(lesson, context={'statuses': statuses}).data,
            'questions': questions,
        })


class LessonCompleteView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=['Darslar'], request=s.LessonCompleteSerializer, responses=s.LessonResultSerializer,
                   summary="Darsni yakunlaş — XP serverda hisoblanadi")
    def post(self, request, key):
        lesson = get_object_or_404(Lesson, key=key)
        ser = s.LessonCompleteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        lessons = ordered_lessons()
        statuses = lesson_statuses(lessons, completed_keys(request.user))
        if statuses.get(lesson.key) == 'locked':
            return Response({'detail': "Bu dars hali oçilmagan. Avvalgi darslarni yakunlang."},
                            status=status.HTTP_403_FORBIDDEN)

        passed, xp = compute_xp(lesson, data['mistakes'])
        score = round(data['correct'] * 100 / data['total'])
        first, bonus = False, 0

        with transaction.atomic():
            profile = UserProfile.objects.select_for_update().get_or_create(user=request.user)[0]
            if passed:
                completion, created = LessonCompletion.objects.get_or_create(
                    user=request.user, lesson=lesson, defaults={'xp_earned': xp, 'best_score': score},
                )
                if created:
                    first = True
                    profile.total_xp += xp  # the row is locked
                    profile.save(update_fields=['total_xp'])
                else:
                    # Replays are welcome but give no extra XP (same as the website)
                    completion.attempts = F('attempts') + 1
                    completion.best_score = max(completion.best_score, score)
                    completion.save(update_fields=['attempts', 'best_score', 'updated_at'])
                bonus = award_daily_bonus(request.user, profile)

        keys = [l.key for l in lessons]
        idx = keys.index(lesson.key)
        return Response(s.LessonResultSerializer({
            'lesson': lesson.key,
            'passed': passed,
            'first_completion': first,
            'xp_earned': xp if first else 0,
            'daily_bonus': bonus,
            'total_xp': profile.total_xp,
            'score': score,
            'next_lesson': keys[idx + 1] if passed and idx + 1 < len(keys) else None,
            'daily': daily_progress(request.user, profile),
        }).data)


# ==========================================================================
# Translator
# ==========================================================================

class TranslateView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = 'translate'

    @extend_schema(tags=['Tarjimon'], request=s.TranslateInputSerializer, responses=s.TranslateResultSerializer,
                   summary="Matn → imo-işora ketma-ketligi (söz videolari yoki daktil harflar)")
    def post(self, request):
        ser = s.TranslateInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        text = ser.validated_data['text']
        out = []
        for seg in translate(text):
            if seg['type'] == 'word':
                w = seg['word']
                out.append({'type': 'word', 'text': seg['text'], 'word_id': w.id,
                            'video': media_url(request, w.video), 'image': media_url(request, w.image)})
            else:
                out.append({'type': 'letters', 'text': seg['text'], 'letters': [
                    {'letter': l.letter, 'image': media_url(request, l.image), 'video': media_url(request, l.video)}
                    for l in seg['letters']
                ]})
        return Response({'text': text, 'segments': out})
