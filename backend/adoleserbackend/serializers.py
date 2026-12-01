import re

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import (
    Activity,
    ActivityReview,
    Address,
    Category,
    Favorite,
    Instance,
    InstanceReview,
    User,
)
from .utils import (
    clear_reset_code,
    is_reset_code_valid,
    send_password_reset_email,
    set_password_reset_code,
    timezone,
)

UserModel = get_user_model()


# Função que serve para prevenir que o back receba tags como <script> / <h1> / etc
def validate_no_html_tags(value):
    if isinstance(value, str) and re.search(r"<[^>]*>", value):
        raise serializers.ValidationError(
            "Caracteres inválidos detectados. Tags HTML e scripts não são permitidos."
        )
    return value


class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True, required=True, validators=[validate_password]
    )
    password2 = serializers.CharField(
        write_only=True, required=True, label="Confirm password"
    )
    email = serializers.EmailField(required=True)
    name = serializers.CharField(required=True, validators=[validate_no_html_tags])

    class Meta:
        model = UserModel
        fields = ("username", "email", "password", "password2", "name", "birth_date")
        extra_kwargs = {"birth_date": {"required": False}}

    def validate_email(self, value):
        if UserModel.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with that email already exists.")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password2"]:
            raise serializers.ValidationError(
                {"password": "Password fields didn't match."}
            )
        return attrs

    def create(self, validated_data):
        user = UserModel.objects.create_user(
            username=validated_data["username"],
            email=validated_data["email"],
            name=validated_data["name"],
            birth_date=validated_data.get("birth_date"),
        )
        user.set_password(validated_data["password"])
        user.save()
        return user


class UserSerializer(serializers.ModelSerializer):
    """
    Serializer for displaying user information (read-only for most fields)
    """

    role = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = UserModel
        fields = (
            "id",
            "username",
            "email",
            "name",
            "birth_date",
            "role",
            "date_joined",
            "last_login",
        )
        read_only_fields = ("id", "role", "date_joined", "last_login")


class UserProfileUpdateSerializer(serializers.ModelSerializer):
    # protegendo o nome na atualização de perfil
    name = serializers.CharField(required=False, validators=[validate_no_html_tags])

    class Meta:
        model = UserModel
        fields = ("email", "name", "birth_date", "username")
        extra_kwargs = {
            "email": {"required": False},
            "birth_date": {"required": False},
        }

    def validate_email(self, value):
        user = self.context["request"].user
        if UserModel.objects.filter(email__iexact=value).exclude(pk=user.pk).exists():
            raise serializers.ValidationError(
                "This email is already in use by another account."
            )
        return value


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = ["id", "cep", "street", "number"]


class InstanceSerializer(serializers.ModelSerializer):
    address = AddressSerializer()
    # protegendo os campos de texto da Instância
    name = serializers.CharField(validators=[validate_no_html_tags])
    description = serializers.CharField(validators=[validate_no_html_tags])

    class Meta:
        model = Instance
        fields = [
            "id",
            "name",
            "description",
            "nota",
            "address",
            "latitude",
            "longitude",
        ]

    def create(self, validated_data):
        address_data = validated_data.pop("address", None)
        address = Address.objects.create(**address_data) if address_data else None
        instance = Instance.objects.create(address=address, **validated_data)
        return instance

    def update(self, instance, validated_data):
        address_data = validated_data.pop("address", None)
        if address_data:
            if instance.address:
                for attr, value in address_data.items():
                    setattr(instance.address, attr, value)
                instance.address.save()
            else:
                instance.address = Address.objects.create(**address_data)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance

    def validate_nota(self, value):
        if value < 0 or value > 10:
            raise serializers.ValidationError("The grade needs to be between 0 and 10.")
        return value

    def validate_latitude(self, value):
        if value is not None:
            if not (-90 <= value <= 90):
                raise serializers.ValidationError(
                    "Latitude must be between -90 and 90 degrees."
                )
        return value

    def validate_longitude(self, value):
        if value is not None:
            if not (-180 <= value <= 180):
                raise serializers.ValidationError(
                    "Longitude must be between -180 and 180 degrees."
                )
        return value

    def validate_address(self, value):
        if not value:
            raise serializers.ValidationError("Address details cannot be empty.")
        for field in ["cep", "street", "number"]:
            field_value = value.get(field)
            if field_value:
                validate_no_html_tags(field_value)
        return value


class CategorySerializer(serializers.ModelSerializer):
    # protegendo o campo de texto das Categorias
    name = serializers.CharField(validators=[validate_no_html_tags])

    class Meta:
        model = Category
        fields = ["id", "name"]


class ActivitySerializer(serializers.ModelSerializer):
    # protegendo os campos de texto da Atividade
    name = serializers.CharField(validators=[validate_no_html_tags])
    description = serializers.CharField(validators=[validate_no_html_tags])

    # adicionando validação para os campos de contato (assumindo que possam ser texto livre)
    registration_mode = serializers.CharField(
        validators=[validate_no_html_tags],
        required=False,
        allow_blank=True,
        allow_null=True,
    )
    contact_phone = serializers.CharField(
        validators=[validate_no_html_tags],
        required=False,
        allow_blank=True,
        allow_null=True,
    )
    contact_socialnetwork = serializers.CharField(
        validators=[validate_no_html_tags],
        required=False,
        allow_blank=True,
        allow_null=True,
    )

    categories = serializers.SlugRelatedField(
        many=True, queryset=Category.objects.all(), slug_field="name"
    )

    # Read-only attributes for map integration mapping directly from Instance
    latitude = serializers.DecimalField(
        source="instance.latitude", max_digits=10, decimal_places=8, read_only=True
    )
    longitude = serializers.DecimalField(
        source="instance.longitude", max_digits=11, decimal_places=8, read_only=True
    )
    instance_name = serializers.CharField(source="instance.name", read_only=True)

    # Custom read-only field for address details from Instance -> Address
    instance_address = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Activity
        fields = [
            "id",
            "name",
            "description",
            "nota",
            "instance",
            "instance_name",
            "horario",
            "categories",
            "registration_mode",
            "target_age",
            "contact_email",
            "contact_phone",
            "contact_socialnetwork",
            "latitude",
            "longitude",
            "instance_address",
        ]

    def get_instance_address(self, obj):
        if obj.instance and obj.instance.address:
            addr = obj.instance.address
            return f"{addr.street or ''}, {addr.number or ''} - {addr.cep or ''}".strip(
                " ,-"
            )
        return ""

    def validate_nota(self, value):
        if value < 0 or value > 10:
            raise serializers.ValidationError("The grade needs to be between 0 and 10.")
        return value

    def validate_horario(self, value):
        if value and value < timezone.now():
            raise serializers.ValidationError("The start time cannot be in the past.")
        return value


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True, validators=[validate_password])

    def validate_old_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Senha antiga incorreta")
        return value

    def update(self, instance, validated_data):
        instance.set_password(validated_data["new_password"])
        instance.save()
        return instance


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)

    def validate_email(self, value):
        if not UserModel.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "Não existe nenhum usuário com este email."
            )
        return value

    def create(self, validated_data):
        email = validated_data["email"]
        user = UserModel.objects.get(email__iexact=email)
        code = set_password_reset_code(user)
        send_password_reset_email(user, code)
        return user


class PasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    reset_code = serializers.CharField(max_length=6, required=True)
    new_password = serializers.CharField(
        write_only=True, required=True, validators=[validate_password]
    )
    confirm_password = serializers.CharField(write_only=True, required=True)

    def validate_email(self, value):
        if not UserModel.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "Não existe nenhum usuário com este email."
            )
        return value

    def validate(self, attrs):
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError(
                {"confirm_password": "As senhas não coincidem."}
            )
        return attrs

    def create(self, validated_data):
        user = UserModel.objects.get(email__iexact=validated_data["email"])
        if not is_reset_code_valid(user, validated_data["reset_code"]):
            raise serializers.ValidationError(
                {"reset_code": "Código inválido ou expirado."}
            )
        user.set_password(validated_data["new_password"])
        clear_reset_code(user)
        user.save()
        return user


class InstanceReviewSerializer(serializers.ModelSerializer):
    # protegendo os campos de texto da Review de Instância
    name = serializers.CharField(validators=[validate_no_html_tags])
    description = serializers.CharField(validators=[validate_no_html_tags])

    user = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = InstanceReview
        fields = ["id", "name", "description", "nota", "user", "instance"]

    def validate_nota(self, value):
        if not 0 <= value <= 10:
            raise serializers.ValidationError("The grade needs to be between 0 and 10.")
        return value


class FavoriteSerializer(serializers.ModelSerializer):
    activity = ActivitySerializer(read_only=True)
    activity_id = serializers.PrimaryKeyRelatedField(
        source="activity",
        queryset=Activity.objects.all(),
        write_only=True,
    )

    class Meta:
        model = Favorite
        fields = ["id", "activity", "activity_id", "created_at"]
        read_only_fields = ["id", "created_at"]


class ActivityReviewSerializer(serializers.ModelSerializer):
    # protegendo os campos de texto da Review de Atividade
    name = serializers.CharField(validators=[validate_no_html_tags])
    description = serializers.CharField(validators=[validate_no_html_tags])

    user = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = ActivityReview
        fields = ["id", "name", "description", "nota", "user", "activity"]

    def validate_nota(self, value):
        if not 0 <= value <= 10:
            raise serializers.ValidationError("The grade needs to be between 0 and 10.")
        return value
