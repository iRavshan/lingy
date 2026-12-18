from drf_spectacular.contrib.rest_framework_simplejwt import SimpleJWTScheme


class StreakJWTScheme(SimpleJWTScheme):
    """Documents StreakJWTAuthentication as a normal Bearer JWT in Swagger."""
    target_class = 'apps.api.authentication.StreakJWTAuthentication'
    name = 'jwtAuth'
