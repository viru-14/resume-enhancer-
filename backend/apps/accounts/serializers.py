from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

User = get_user_model()

EMAIL_TAKEN_MESSAGE = "A user with this email address already exists."


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "full_name", "date_joined")
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    class Meta:
        model = User
        fields = ("email", "full_name", "password")

    def validate_email(self, value: str) -> str:
        # Lowercase before uniqueness so Foo@x.com and foo@x.com collide here,
        # with a clear field error, instead of at the database constraint.
        value = value.lower()
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError(EMAIL_TAKEN_MESSAGE, code="unique")
        return value

    def validate(self, attrs: dict) -> dict:
        # Run Django's password validators with user context so the similarity
        # validator can compare the password against email/name.
        candidate = User(email=attrs.get("email", ""), full_name=attrs.get("full_name", ""))
        try:
            validate_password(attrs["password"], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs

    def create(self, validated_data: dict) -> User:
        try:
            return User.objects.create_user(**validated_data)
        except IntegrityError as exc:
            # Race window between the uniqueness check and the insert.
            raise serializers.ValidationError({"email": [EMAIL_TAKEN_MESSAGE]}) from exc


class LoginSerializer(TokenObtainPairSerializer):
    """SimpleJWT's pair serializer, extended to return the user alongside the
    tokens so the frontend logs in with a single round-trip."""

    def validate(self, attrs: dict) -> dict:
        tokens = super().validate(attrs)
        return {"user": UserSerializer(self.user).data, "tokens": tokens}
