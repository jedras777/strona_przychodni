from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import MeView, DoctorListView, AppointmentViewSet

router = DefaultRouter()
router.register(r"appointments", AppointmentViewSet, basename="appointments")

urlpatterns = [
    path("me", MeView.as_view()),
    path("doctors", DoctorListView.as_view()),
    path("", include(router.urls)),
]
