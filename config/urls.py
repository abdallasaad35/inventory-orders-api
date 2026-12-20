from django.contrib import admin
from django.urls import include, path
from drf_spectacular.utils import extend_schema
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.authtoken.serializers import AuthTokenSerializer
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.routers import DefaultRouter

from catalog.serializers import ApiRootSerializer
from catalog.views import (
    CustomerViewSet,
    InventoryMovementViewSet,
    OrderViewSet,
    ProductViewSet,
    health,
)

router = DefaultRouter()
router.register("customers", CustomerViewSet, basename="customer")
router.register("products", ProductViewSet, basename="product")
router.register("orders", OrderViewSet, basename="order")
router.register("inventory-movements", InventoryMovementViewSet, basename="inventory-movement")


@extend_schema(responses=ApiRootSerializer)
@api_view(["GET"])
@permission_classes([AllowAny])
def api_root(request):
    return Response(
        {
            "service": "Inventory and Orders API",
            "health": request.build_absolute_uri("/api/health/"),
            "api": request.build_absolute_uri("/api/v1/"),
            "documentation": request.build_absolute_uri("/api/docs/"),
            "authentication": request.build_absolute_uri("/api/v1/auth/token/"),
        }
    )


urlpatterns = [
    path("", api_root, name="api-root"),
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/v1/auth/token/", ObtainAuthToken.as_view(serializer_class=AuthTokenSerializer)),
    path("api/v1/", include(router.urls)),
    path("api/schema/", SpectacularAPIView.as_view(permission_classes=[AllowAny]), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(permission_classes=[AllowAny], url_name="schema"),
        name="swagger-ui",
    ),
]
