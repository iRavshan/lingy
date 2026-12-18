from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.users.models import UserProfile


class StreakJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result is not None:
            user = result[0]
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.check_and_update_streak()
        return result
