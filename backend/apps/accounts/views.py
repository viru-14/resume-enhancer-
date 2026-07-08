from contextlib import suppress

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.accounts.serializers import LoginSerializer, RegisterSerializer, UserSerializer


class RegisterView(APIView):
    """Create a student account and log it in (returns user + token pair)."""

    permission_classes = (AllowAny,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "auth"

    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "user": UserSerializer(user).data,
                "tokens": {"refresh": str(refresh), "access": str(refresh.access_token)},
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(TokenObtainPairView):
    """Email + password → {user, tokens}."""

    serializer_class = LoginSerializer
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "auth"


class RefreshView(TokenRefreshView):
    """Refresh rotation: returns a new access AND a new refresh token; the
    used refresh token is blacklisted (see SIMPLE_JWT settings)."""

    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "auth"


class LogoutView(APIView):
    """Blacklist the presented refresh token. Idempotent: expired, unknown or
    missing tokens still answer 204 — logout must never fail client-side."""

    permission_classes = (AllowAny,)

    def post(self, request: Request) -> Response:
        refresh = request.data.get("refresh", "") if isinstance(request.data, dict) else ""
        if refresh:
            with suppress(TokenError):
                RefreshToken(refresh).blacklist()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """The authenticated student's own profile."""

    def get(self, request: Request) -> Response:
        return Response(UserSerializer(request.user).data)
