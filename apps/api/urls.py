from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework_simplejwt.views import TokenRefreshView

from . import schema  # noqa: F401  (registers the OpenAPI auth extension)
from . import views

app_name = 'api'

urlpatterns = [
    # Auth
    path('auth/register/', views.RegisterView.as_view(), name='register'),
    path('auth/login/', views.LoginView.as_view(), name='login'),
    path('auth/google/', views.GoogleLoginView.as_view(), name='google-login'),
    path('auth/telegram/', views.TelegramLoginView.as_view(), name='telegram-login'),
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('auth/logout/', views.LogoutView.as_view(), name='logout'),
    path('auth/password/change/', views.PasswordChangeView.as_view(), name='password-change'),

    # Profile & progress
    path('me/', views.MeView.as_view(), name='me'),
    path('me/social/<str:provider>/', views.SocialDisconnectView.as_view(), name='social-disconnect'),
    path('me/streak/', views.StreakView.as_view(), name='streak'),
    path('me/progress/', views.ProgressView.as_view(), name='progress'),
    path('me/hearts/', views.HeartsView.as_view(), name='hearts'),
    path('me/hearts/lose/', views.HeartLoseView.as_view(), name='hearts-lose'),
    path('me/achievements/', views.AchievementsView.as_view(), name='achievements'),
    path('me/progress/import/', views.ProgressImportView.as_view(), name='progress-import'),
    path('onboarding/options/', views.OnboardingOptionsView.as_view(), name='onboarding-options'),

    # Content
    path('alphabet/', views.AlphabetView.as_view(), name='alphabet'),
    path('dictionary/topics/', views.TopicListView.as_view(), name='topics'),
    path('dictionary/words/', views.WordListView.as_view(), name='words'),
    path('dictionary/words/<int:pk>/', views.WordDetailView.as_view(), name='word-detail'),

    # Course
    path('course/', views.CourseView.as_view(), name='course'),
    path('lessons/<str:key>/', views.LessonDetailView.as_view(), name='lesson-detail'),
    path('lessons/<str:key>/complete/', views.LessonCompleteView.as_view(), name='lesson-complete'),

    # Translator
    path('translate/', views.TranslateView.as_view(), name='translate'),

    # Docs
    path('schema/', SpectacularAPIView.as_view(), name='schema'),
    path('docs/', SpectacularSwaggerView.as_view(url_name='api:schema'), name='docs'),
]
