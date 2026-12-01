from django.db.models import Count, Q
from django.db.models.functions import ExtractHour
from django.shortcuts import render
from rest_framework import generics, permissions, status, views, viewsets
from rest_framework.decorators import action
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import (
    Activity,
    ActivityReview,
    Category,
    Favorite,
    Instance,
    InstanceReview,
    User,
)
from .permissions import IsAdminOrSuperOrReadOnly, IsOwnerOrSuperOrReadOnly
from .serializers import (
    ActivityReviewSerializer,
    ActivitySerializer,
    CategorySerializer,
    ChangePasswordSerializer,
    FavoriteSerializer,
    InstanceReviewSerializer,
    InstanceSerializer,
    PasswordResetRequestSerializer,
    PasswordResetSerializer,
    UserProfileUpdateSerializer,
    UserRegistrationSerializer,
    UserSerializer,
)
from .utils import (
    clear_reset_code,
    is_reset_code_valid,
    send_password_reset_email,
    set_password_reset_code,
)


class HomeSummaryView(views.APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(
            {
                "statistics": {
                    "locations_available": Instance.objects.count(),
                    "activities_available": Activity.objects.count(),
                    "categories_available": Category.objects.count(),
                    "reviews": (
                        InstanceReview.objects.count() + ActivityReview.objects.count()
                    ),
                },
                "carousel": [
                    {"image": "assets/images/img1.jpg"},
                    {"image": "assets/images/img2.jpg"},
                    {"image": "assets/images/img3.jpg"},
                    {"image": "assets/images/img4.jpg"},
                    {"image": "assets/images/img5.jpg"},
                ],
            }
        )


class UserRegistrationView(generics.CreateAPIView):
    queryset = User.objects.all()
    permission_classes = (AllowAny,)
    serializer_class = UserRegistrationSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                "message": "User registered successfully. Please log in.",
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class CustomTokenObtainPairView(TokenObtainPairView):
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            user = User.objects.get(username=request.data["username"])
            response.data["user"] = UserSerializer(user).data
        return response


class LogoutView(views.APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request):
        try:
            refresh_token = request.data["refresh"]
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response(
                {"message": "Successfully logged out."}, status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {"error": "Logout failed.", "details": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )


class UserProfileView(generics.RetrieveUpdateDestroyAPIView):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = (IsAuthenticated,)

    def get_object(self):
        return self.request.user

    def get_serializer_class(self):
        if self.request.method == "PUT" or self.request.method == "PATCH":
            return UserProfileUpdateSerializer
        return UserSerializer


class InstanceViewSet(
    viewsets.ModelViewSet
):  # viewset implementa o CRUD automaticamente
    queryset = Instance.objects.all()  # Define o conjunto de dados base
    serializer_class = InstanceSerializer  # Especifica o serializer que esta view usará
    permission_classes = [
        IsAdminOrSuperOrReadOnly,
        IsOwnerOrSuperOrReadOnly,
    ]  # Exemplo de permissão

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    # cria a rota: GET /instances/{id}/activities/
    @action(detail=True, methods=["get"])
    def activities(self, request, pk=None):
        obj = self.get_object()

        atividades_da_instancia = Activity.objects.filter(instance=obj)
        serializer = ActivitySerializer(atividades_da_instancia, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get"])
    def categories(self, request, pk=None):
        obj = self.get_object()

        categorias_da_instancia = Category.objects.filter(
            activities__instance=obj
        ).distinct()
        serializer = CategorySerializer(categorias_da_instancia, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get"])
    def reviews(self, request, pk=None):
        obj = self.get_object()

        reviews_da_instancia = InstanceReview.objects.filter(instance=obj)
        serializer = InstanceReviewSerializer(reviews_da_instancia, many=True)
        return Response(serializer.data)


class ActivityViewSet(viewsets.ModelViewSet):
    queryset = Activity.objects.all()
    serializer_class = ActivitySerializer
    permission_classes = [IsAdminOrSuperOrReadOnly, IsOwnerOrSuperOrReadOnly]

    def get_queryset(self):
        queryset = super().get_queryset()

        search_query = self.request.query_params.get("search", None)
        target_age = self.request.query_params.get("target_age", None)
        cep = self.request.query_params.get("cep", None)
        period = self.request.query_params.get("period", None)
        category = self.request.query_params.get("category", None)

        if search_query:
            queryset = queryset.filter(
                Q(name__icontains=search_query) | Q(description__icontains=search_query)
            )

        if target_age and target_age.isdigit():
            # In a real scenario you might have min_age and max_age.
            # Assuming an exact match or target check for now.
            queryset = queryset.filter(target_age=int(target_age))

        if cep:
            queryset = queryset.filter(instance__address__cep__icontains=cep)

        if category:
            queryset = queryset.filter(categories__name__iexact=category)

        if period:
            period = period.lower()
            if period == "manha":
                queryset = queryset.filter(horario__hour__gte=6, horario__hour__lt=12)
            elif period == "tarde":
                queryset = queryset.filter(horario__hour__gte=12, horario__hour__lt=18)
            elif period == "noite":
                queryset = queryset.filter(horario__hour__gte=18, horario__hour__lt=24)

        return queryset.distinct()

    @action(detail=True, methods=["get"])
    def instances(self, request, pk=None):
        obj = self.get_object()

        instancias_da_atividade = obj.instance
        serializer = InstanceSerializer([instancias_da_atividade], many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get"])
    def categories(self, request, pk=None):
        obj = self.get_object()

        categorias_da_atividade = obj.categories.all()
        serializer = CategorySerializer(categorias_da_atividade, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get"])
    def reviews(self, request, pk=None):
        obj = self.get_object()

        reviews_da_atividade = ActivityReview.objects.filter(activity=obj)
        serializer = ActivityReviewSerializer(reviews_da_atividade, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get"])
    def related(self, request, pk=None):
        # recomendações se baseiam unicamente no n° de categorias em comum (desempate segundo nota da atividade)
        target_activity = self.get_object()
        target_categories = target_activity.categories.all()

        related_qs = (
            Activity.objects.exclude(id=target_activity.id)
            .filter(categories__in=target_categories)
            .annotate(shared_count=Count("categories"))
            .order_by("-shared_count", "-nota")[:10]
        )

        serializer = self.get_serializer(related_qs, many=True)
        return Response(serializer.data)

    def perform_create(self, serializer):
        serializer.save(
            created_by=self.request.user
        )  # Define o usuário logado como autor da atividade


class FavoriteViewSet(viewsets.ModelViewSet):
    serializer_class = FavoriteSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "post", "delete", "head", "options"]

    def get_queryset(self):
        return Favorite.objects.filter(user=self.request.user).select_related(
            "activity", "activity__instance"
        )

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ChangePasswordView(generics.UpdateAPIView):
    serializer_class = ChangePasswordSerializer
    model = User
    permission_classes = (permissions.IsAuthenticated,)

    def get_object(self):
        return self.request.user

    def update(self, request, *args, **kwargs):
        self.object = self.get_object()
        serializer = self.get_serializer(
            instance=self.object, data=request.data, context={"request": request}
        )

        if serializer.is_valid():
            self.perform_update(serializer)
            return Response(
                {"detail": "Senha atualizada com sucesso."}, status=status.HTTP_200_OK
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PasswordResetRequestView(GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = PasswordResetRequestSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {"message": "Se o email existir, você receberá um código de recuperação."},
            status=status.HTTP_200_OK,
        )


class PasswordResetConfirmView(GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = PasswordResetSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {"message": "Senha redefinida com sucesso."}, status=status.HTTP_200_OK
        )


class InstanceReviewViewSet(viewsets.ModelViewSet):
    queryset = InstanceReview.objects.all()
    serializer_class = InstanceReviewSerializer
    permission_classes = [
        permissions.IsAuthenticatedOrReadOnly,
        IsOwnerOrSuperOrReadOnly,
    ]

    # salva automaticamente o usuário logado como o autor na review
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


# descomentar qnd model Activity for implementado
class ActivityReviewViewSet(viewsets.ModelViewSet):
    queryset = ActivityReview.objects.all()
    serializer_class = ActivityReviewSerializer
    permission_classes = [
        permissions.IsAuthenticatedOrReadOnly,
        IsOwnerOrSuperOrReadOnly,
    ]

    # # salva automaticamente o usuário logado como o autor na review
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class CategoryListView(generics.ListAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
