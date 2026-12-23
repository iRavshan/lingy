from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from apps.learn.models import Lesson, Letter, Topic, Unit, Word
from apps.users.models import UserProfile
from apps.users.streak import MAX_FREEZES
from apps.users.views import PASSWORD_ERRORS_UZ

from .utils import media_url


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def tokens_for(user):
    refresh = RefreshToken.for_user(user)
    return {'access': str(refresh.access_token), 'refresh': str(refresh)}


def check_password_strength(password, user=None):
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError([
            PASSWORD_ERRORS_UZ.get(e.code, msg) for e, msg in zip(exc.error_list, exc.messages)
        ])
    return password


class MediaMixin:
    def media(self, path):
        return media_url(self.context.get('request'), path)


# --------------------------------------------------------------------------
# Auth & profile
# --------------------------------------------------------------------------

class TokenPairSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    purpose = serializers.CharField(source='profile.purpose')
    level = serializers.CharField(source='profile.level')
    daily_goal = serializers.CharField(source='profile.daily_goal')
    onboarding_completed = serializers.BooleanField(source='profile.onboarding_completed')
    total_xp = serializers.IntegerField(source='profile.total_xp')
    current_streak = serializers.IntegerField(source='profile.current_streak')
    longest_streak = serializers.IntegerField(source='profile.longest_streak')
    has_password = serializers.SerializerMethodField()
    providers = serializers.SerializerMethodField(help_text="Ulangan xizmatlar: google, telegram")
    telegram_username = serializers.SerializerMethodField()
    avatar = serializers.SerializerMethodField(help_text="Avatar kaliti (static/img/avatars/<kalit>.svg)")
    status = serializers.CharField(source='profile.status', help_text="Status belgisi kaliti; böş — yöq")

    class Meta:
        model = User
        fields = [
            'id', 'email', 'full_name', 'first_name', 'last_name', 'date_joined',
            'purpose', 'level', 'daily_goal', 'onboarding_completed',
            'total_xp', 'current_streak', 'longest_streak',
            'has_password', 'providers', 'telegram_username', 'avatar', 'status',
        ]
        read_only_fields = fields

    def get_full_name(self, user) -> str:
        return user.get_full_name()

    def get_avatar(self, user) -> str:
        from apps.users.avatars import avatar_key
        return avatar_key(user, getattr(user, 'profile', None))

    def get_has_password(self, user) -> bool:
        return user.has_usable_password()

    def _accounts(self, user):
        if not hasattr(user, '_social_cache'):
            user._social_cache = list(user.socialaccount_set.all())
        return user._social_cache

    def get_providers(self, user) -> list[str]:
        return sorted({a.provider for a in self._accounts(user)})

    def get_telegram_username(self, user) -> str | None:
        for a in self._accounts(user):
            if a.provider == 'telegram':
                return (a.extra_data or {}).get('username') or None
        return None


class AuthResponseSerializer(serializers.Serializer):
    user = UserSerializer()
    tokens = TokenPairSerializer()


class RegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})

    def validate_full_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Ismingizni kiriting.")
        return value

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists() or User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("Uşbu elektron poçta röyxatdan ötgan.")
        return value

    def validate(self, attrs):
        probe = User(username=attrs['email'], email=attrs['email'], first_name=attrs['full_name'])
        check_password_strength(attrs['password'], user=probe)
        return attrs

    def create(self, validated):
        first, _, last = validated['full_name'].partition(' ')
        user = User.objects.create_user(
            username=validated['email'], email=validated['email'], password=validated['password'],
            first_name=first, last_name=last,
        )
        UserProfile.objects.get_or_create(user=user)
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})

    def validate(self, attrs):
        email = attrs['email'].strip().lower()
        existing = User.objects.filter(username__iexact=email).only('username').first()
        user = authenticate(
            self.context.get('request'),
            username=existing.username if existing else email,
            password=attrs['password'],
        )
        if user is None or not user.is_active:
            raise serializers.ValidationError("Elektron poçta yoki parol notöğri kiritildi.")
        attrs['user'] = user
        return attrs


class GoogleLoginSerializer(serializers.Serializer):
    id_token = serializers.CharField(help_text="Google Sign-In SDK qaytargan ID token")


class TelegramLoginSerializer(serializers.Serializer):
    """Exactly the fields Telegram Login returns; all of them take part in the signature."""
    id = serializers.IntegerField()
    first_name = serializers.CharField(required=False, allow_blank=True)
    last_name = serializers.CharField(required=False, allow_blank=True)
    username = serializers.CharField(required=False, allow_blank=True)
    photo_url = serializers.CharField(required=False, allow_blank=True)
    auth_date = serializers.IntegerField()
    hash = serializers.CharField()


class SocialAuthResponseSerializer(AuthResponseSerializer):
    created = serializers.BooleanField(help_text="true — yangi akkaunt oçildi (onboarding körsating)")


class RefreshInputSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(
        write_only=True, required=False, allow_blank=True,
        help_text="Google/Telegram orqali oçilgan, paroli yöq akkauntlar uçun şart emas",
    )
    new_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = self.context['request'].user
        if user.has_usable_password() and not user.check_password(attrs.get('old_password') or ''):
            raise serializers.ValidationError({'old_password': ["Joriy parol notöğri."]})
        return attrs

    def validate_new_password(self, value):
        return check_password_strength(value, user=self.context['request'].user)


class AccountDeleteSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, required=False, allow_blank=True,
                                     help_text="Paroli bor akkauntlar uçun")
    confirm = serializers.BooleanField(required=False, default=False,
                                       help_text="Paroli yöq (Google/Telegram) akkauntlar uçun: true")

    def validate(self, attrs):
        user = self.context['request'].user
        if user.has_usable_password():
            if not user.check_password(attrs.get('password') or ''):
                raise serializers.ValidationError({'password': ["Parol notöğri."]})
        elif not attrs.get('confirm'):
            raise serializers.ValidationError({'confirm': ["Öçirişni tasdiqlang (confirm: true)."]})
        return attrs


class ProfileUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, required=False)
    purpose = serializers.ChoiceField(choices=UserProfile.PURPOSE_CHOICES, required=False)
    level = serializers.ChoiceField(choices=UserProfile.LEVEL_CHOICES, required=False)
    daily_goal = serializers.ChoiceField(choices=UserProfile.GOAL_CHOICES, required=False)
    onboarding_completed = serializers.BooleanField(required=False)
    avatar = serializers.ChoiceField(choices=[], required=False)
    status = serializers.ChoiceField(choices=[], required=False, allow_blank=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.users.avatars import AVATARS, STATUSES
        self.fields['avatar'].choices = [(k, k) for k in AVATARS]
        self.fields['status'].choices = STATUSES

    def update(self, user, validated):
        if 'full_name' in validated:
            first, _, last = validated.pop('full_name').strip().partition(' ')
            user.first_name, user.last_name = first, last
            user.save(update_fields=['first_name', 'last_name'])
        profile, _ = UserProfile.objects.get_or_create(user=user)
        for field, value in validated.items():
            setattr(profile, field, value)
        if validated:
            profile.save()
        return user


class ChoiceSerializer(serializers.Serializer):
    value = serializers.CharField()
    label = serializers.CharField()


class OnboardingOptionsSerializer(serializers.Serializer):
    purpose = ChoiceSerializer(many=True)
    level = ChoiceSerializer(many=True)
    daily_goal = ChoiceSerializer(many=True)


class StreakDaySerializer(serializers.Serializer):
    name = serializers.CharField()
    date = serializers.DateField()
    status = serializers.ChoiceField(choices=['active', 'freeze', 'missed', 'future'])
    is_today = serializers.BooleanField()


class HeartsSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    max = serializers.IntegerField()
    next_in = serializers.IntegerField(allow_null=True, help_text="Keyingi yurakkaça soniya; töla bölsa null")


class StreakSerializer(serializers.Serializer):
    current_streak = serializers.IntegerField()
    longest_streak = serializers.IntegerField()
    freezes_left = serializers.IntegerField()
    freezes_total = serializers.IntegerField(default=MAX_FREEZES)
    week = StreakDaySerializer(many=True)


# --------------------------------------------------------------------------
# Content
# --------------------------------------------------------------------------

class LetterSerializer(MediaMixin, serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    video = serializers.SerializerMethodField()

    class Meta:
        model = Letter
        fields = ['id', 'letter', 'order', 'type', 'word', 'description', 'image', 'video']

    def get_image(self, obj) -> str | None:
        return self.media(obj.image)

    def get_video(self, obj) -> str | None:
        return self.media(obj.video)


class TopicSerializer(serializers.ModelSerializer):
    word_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Topic
        fields = ['id', 'slug', 'name', 'emoji', 'order', 'word_count']


class WordSerializer(MediaMixin, serializers.ModelSerializer):
    topic = serializers.SlugRelatedField(slug_field='slug', read_only=True)
    image = serializers.SerializerMethodField()
    video = serializers.SerializerMethodField()

    class Meta:
        model = Word
        fields = ['id', 'word', 'topic', 'emoji', 'syllables', 'image', 'video']

    def get_image(self, obj) -> str | None:
        return self.media(obj.image)

    def get_video(self, obj) -> str | None:
        return self.media(obj.video)


class LessonSerializer(serializers.ModelSerializer):
    letters = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()

    class Meta:
        model = Lesson
        fields = ['key', 'kind', 'title', 'description', 'xp', 'letters', 'hearts', 'question_count', 'status']

    def get_letters(self, obj) -> list[str]:
        return obj.letter_list

    def get_status(self, obj) -> str:
        return self.context.get('statuses', {}).get(obj.key, 'locked')


class UnitSerializer(serializers.ModelSerializer):
    lessons = serializers.SerializerMethodField()

    class Meta:
        model = Unit
        fields = ['id', 'title', 'description', 'icon', 'order', 'lessons']

    def get_lessons(self, obj) -> list[dict]:
        lessons = [l for l in self.context['lessons'] if l.unit_id == obj.id]
        return LessonSerializer(lessons, many=True, context=self.context).data


class CourseSerializer(serializers.Serializer):
    total_lessons = serializers.IntegerField()
    completed_lessons = serializers.IntegerField()
    percent = serializers.IntegerField()
    current_lesson = serializers.CharField(allow_null=True)
    units = UnitSerializer(many=True)


class QuestionSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=['image', 'video'])
    prompt = serializers.CharField()
    media = serializers.URLField()
    answer = serializers.CharField()
    options = serializers.ListField(child=serializers.CharField())


class LessonDetailSerializer(serializers.Serializer):
    lesson = LessonSerializer()
    questions = QuestionSerializer(many=True)


class LessonCompleteSerializer(serializers.Serializer):
    correct = serializers.IntegerField(min_value=0)
    total = serializers.IntegerField(min_value=1)
    mistakes = serializers.IntegerField(min_value=0, required=False, default=0)

    def validate(self, attrs):
        if attrs['correct'] > attrs['total']:
            raise serializers.ValidationError("Töğri javoblar soni umumiy savollardan oşmasligi kerak.")
        return attrs


class ProgressImportSerializer(serializers.Serializer):
    completed_lessons = serializers.ListField(child=serializers.CharField(max_length=20), max_length=200)
    today = serializers.ListField(child=serializers.CharField(max_length=20), max_length=200, required=False,
                                  default=list, help_text="Şulardan bugun tugatilganlari")
    total_xp = serializers.IntegerField(min_value=0, help_text="Qurilmadagi XP; bundan ortiq XP berilmaydi")


class DailySerializer(serializers.Serializer):
    target = serializers.IntegerField()
    done = serializers.IntegerField()
    completed = serializers.BooleanField()


class LessonResultSerializer(serializers.Serializer):
    lesson = serializers.CharField()
    passed = serializers.BooleanField()
    first_completion = serializers.BooleanField()
    xp_earned = serializers.IntegerField()
    daily_bonus = serializers.IntegerField(help_text="Kunlik vazifa hozir bajarilgan bölsa — qöşimça XP")
    total_xp = serializers.IntegerField()
    score = serializers.IntegerField(help_text="Foizda")
    next_lesson = serializers.CharField(allow_null=True)
    daily = DailySerializer()


class ProgressSerializer(serializers.Serializer):
    total_xp = serializers.IntegerField()
    completed_lessons = serializers.ListField(child=serializers.CharField())
    completed_count = serializers.IntegerField()
    total_lessons = serializers.IntegerField()
    percent = serializers.IntegerField()
    current_lesson = serializers.CharField(allow_null=True)
    daily = DailySerializer()
    streak = StreakSerializer()
    hearts = HeartsSerializer()


# --------------------------------------------------------------------------
# Translator
# --------------------------------------------------------------------------

class TranslateInputSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=500, trim_whitespace=True)


class TranslateLetterSerializer(serializers.Serializer):
    letter = serializers.CharField()
    image = serializers.URLField(allow_null=True)
    video = serializers.URLField(allow_null=True)


class TranslateSegmentSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=['word', 'letters'], help_text="word — tayyor video; letters — daktil")
    text = serializers.CharField()
    video = serializers.URLField(required=False, allow_null=True)
    image = serializers.URLField(required=False, allow_null=True)
    word_id = serializers.IntegerField(required=False)
    letters = TranslateLetterSerializer(many=True, required=False)


class TranslateResultSerializer(serializers.Serializer):
    text = serializers.CharField()
    segments = TranslateSegmentSerializer(many=True)


class AchievementSerializer(serializers.Serializer):
    key = serializers.CharField(help_text="Rasm kaliti: static/img/achievements/<kalit>.svg")
    title = serializers.CharField()
    desc = serializers.CharField()
    value = serializers.IntegerField()
    goal = serializers.IntegerField()
    percent = serializers.IntegerField()
    earned = serializers.BooleanField()
    image = serializers.CharField()
