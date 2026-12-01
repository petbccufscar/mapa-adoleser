import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Role(models.TextChoices):
    USER = "USER", "User"
    ADMIN = "ADMIN", "Admin"
    SUPER = "SUPER", "Super"


class User(AbstractUser):
    # username, id, password, email são herdados de AbstractUser
    name = models.CharField("Full Name", max_length=255, blank=True)
    birth_date = models.DateField("Birth date", null=True, blank=True)
    password_reset_code = models.CharField(
        "Password Reset Code", max_length=6, blank=True, null=True
    )
    password_reset_code_expires_at = models.DateTimeField(
        "Password Reset Code Expiry", blank=True, null=True
    )

    role = models.CharField(
        "Role", max_length=10, choices=Role.choices, default=Role.USER
    )

    def __str__(self):
        return self.username


class Address(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cep = models.CharField(max_length=20, blank=True, null=True)
    street = models.CharField(max_length=255, blank=True, null=True)
    number = models.CharField(max_length=20, blank=True, null=True)

    def __str__(self):
        return f"{self.street}, {self.number} - {self.cep}"


class Instance(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(max_length=1023)
    nota = models.FloatField(default=0.0, editable=False)

    # Adding coordinates and address for the instance
    address = models.OneToOneField(
        Address,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="instance",
    )
    latitude = models.DecimalField(
        max_digits=10, decimal_places=8, null=True, blank=True
    )
    longitude = models.DecimalField(
        max_digits=11, decimal_places=8, null=True, blank=True
    )

    created_by = models.ForeignKey(  # guarda o id do user que o criou
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,  # Se o usuário for deletado, o campo fica nulo
        null=True,
        related_name="instances",
    )

    def __str__(self):
        return self.name


class Category(models.Model):
    name = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.name


class Activity(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(max_length=1023)
    nota = models.FloatField(default=0.0, editable=False)
    instance = models.ForeignKey(Instance, on_delete=models.CASCADE)
    horario = models.DateTimeField("Start Time", default=timezone.now)
    categories = models.ManyToManyField(
        Category, related_name="activities", blank=True
    )  # tags
    registration_mode = models.TextField(max_length=255, blank=True, null=True)
    target_age = models.IntegerField("Target Age", blank=True, null=True)

    contact_email = models.EmailField(
        blank=True, null=True, verbose_name="Email para contato"
    )
    contact_phone = models.CharField(
        max_length=20, blank=True, null=True, verbose_name="Telefone / Whatsapp"
    )
    contact_socialnetwork = models.CharField(
        max_length=50, blank=True, null=True, verbose_name="Rede Social"
    )

    created_by = models.ForeignKey(  # Se o usuário for deletado, o campo fica nulo
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,  # Se o usuário for deletado, o campo fica nulo
        null=True,
        related_name="activities",
    )

    def __str__(self):
        return self.name


# classe abstrata
class Review(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(max_length=1023)
    nota = models.IntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(10)], default=5
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE)

    class Meta:
        abstract = True

    def __str__(self):
        return f"{self.name} {self.nota}"


class InstanceReview(Review):  # Herda da classe abstrata Review
    instance = models.ForeignKey(Instance, on_delete=models.CASCADE)


class ActivityReview(Review):  # Herda da classe Review
    activity = models.ForeignKey(Activity, on_delete=models.CASCADE)


class Favorite(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="favorites")
    activity = models.ForeignKey(
        Activity, on_delete=models.CASCADE, related_name="favorites"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "activity"],
                name="unique_user_activity_favorite",
            )
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} - {self.activity}"
