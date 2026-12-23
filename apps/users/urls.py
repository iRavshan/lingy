from django.urls import path
from .views import google_auth_view, telegram_auth_view, login_view, signup_view, logout_view, settings_view, profile_view, welcome_view, onboarding_view, achievements_view

urlpatterns = [
    path('login/', login_view, name='login'),
    path('start/', onboarding_view, name='onboarding'),
    path('signup/', signup_view, name='signup'),
    path('auth/google/', google_auth_view, name='google_auth'),
    path('auth/telegram/', telegram_auth_view, name='telegram_auth'),
    path('logout/', logout_view, name='logout'),
    path('settings/', settings_view, name='settings'),
    path('profile/', profile_view, name='profile'),
    path('achievements/', achievements_view, name='achievements'),
    path('welcome/', welcome_view, name='welcome'),
]