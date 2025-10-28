from django.db import transaction
from rest_framework import generics, viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from .models import Doctor, Appointment
from .serializers import (
    MeSerializer,
    DoctorListSerializer,
    AppointmentSerializer,
    AppointmentCreateSerializer,
    AppointmentPatchSerializer,
)
from .permissions import IsAuthenticatedAny


class MeView(generics.GenericAPIView):
    permission_classes = [IsAuthenticatedAny]

    def get(self, request):
        data = MeSerializer.from_user(request.user).data
        return Response(data)


class DoctorListView(generics.ListAPIView):
    queryset = Doctor.objects.select_related("user").all()
    serializer_class = DoctorListSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        qs = super().get_queryset()
        spec = self.request.query_params.get("specialization")
        if spec:
            qs = qs.filter(specialization__icontains=spec)
        return qs


class AppointmentViewSet(viewsets.ModelViewSet):
    """
    list: GET /api/appointments?mine=1
    create: POST /api/appointments
    partial_update: PATCH /api/appointments/{id}
    """
    permission_classes = [IsAuthenticatedAny]
    queryset = Appointment.objects.select_related("doctor__user", "patient__user").all()

    def get_serializer_class(self):
        if self.action == "create":
            return AppointmentCreateSerializer
        if self.action in ["partial_update", "update"]:
            return AppointmentPatchSerializer
        return AppointmentSerializer

    def get_queryset(self):
        user = self.request.user
        qs = super().get_queryset()

        # mine=1 → pacjent: jego wizyty; lekarz: jego kalendarz
        if self.request.query_params.get("mine") == "1":
            if hasattr(user, "patient"):
                return qs.filter(patient=user.patient)
            if hasattr(user, "doctor"):
                return qs.filter(doctor=user.doctor)
            if user.is_staff:
                return qs
            return qs.none()

        # Admin może filtrować po doctor/patient
        if user.is_staff:
            d = self.request.query_params.get("doctor")
            p = self.request.query_params.get("patient")
            if d:
                qs = qs.filter(doctor_id=d)
            if p:
                qs = qs.filter(patient_id=p)
            return qs

        # Domyślnie nic nie zwracaj, jeśli nie określono mine=1
        return qs.none()

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data, context={"request": request})
        ser.is_valid(raise_exception=True)
        obj = ser.save()
        out = AppointmentSerializer(obj).data
        return Response(out, status=status.HTTP_201_CREATED)

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        ser = self.get_serializer(instance, data=request.data, partial=True, context={"request": request})
        ser.is_valid(raise_exception=True)
        obj = ser.save()
        out = AppointmentSerializer(obj).data
        return Response(out)



from datetime import datetime, timedelta
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.utils.timezone import make_aware
from .models import Doctor, Appointment, Patient

def home_page(request):
    return render(request, "home.html")

def doctors_list_page(request):
    q = request.GET.get("q", "")
    doctors = Doctor.objects.select_related("user").all()
    if q:
        doctors = doctors.filter(
            models.Q(specialization__icontains=q) |
            models.Q(user__first_name__icontains=q) |
            models.Q(user__last_name__icontains=q)
        )
    return render(request, "doctors/list.html", {"doctors": doctors})

@login_required
def appointments_list_page(request):
    user = request.user
    qs = Appointment.objects.select_related("doctor__user", "patient__user")

    # Pacjent widzi swoje wizyty
    if hasattr(user, "patient"):
        qs = qs.filter(patient=user.patient)
    # Lekarz widzi swoje wizyty
    elif hasattr(user, "doctor"):
        qs = qs.filter(doctor=user.doctor)
    # Admin widzi wszystko
    elif user.is_staff:
        pass
    # Inni nic
    else:
        qs = qs.none()

    return render(request, "appointments/list.html", {
        "appointments": qs.order_by("start_dt")
    })
@login_required
def appointment_book_page(request):
    doctors = Doctor.objects.select_related("user").all()
    ctx = {"doctors": doctors, "error": None, "info": None}
    if request.method == "POST":
        doctor_id = request.POST.get("doctor")
        date = request.POST.get("date")
        start = request.POST.get("start")
        duration = int(request.POST.get("duration") or 20)
        note = request.POST.get("patient_note") or ""

        if not (doctor_id and date and start):
            ctx["error"] = "Uzupełnij wszystkie pola."
            return render(request, "appointments/book.html", ctx)

        try:
            doctor = doctors.get(id=doctor_id)
            start_dt = make_aware(datetime.fromisoformat(f"{date}T{start}"))
            end_dt = start_dt + timedelta(minutes=duration)

            # prosta blokada kolizji (na frontend MVP)
            exists = Appointment.objects.filter(
                doctor=doctor,
                start_dt__lt=end_dt,
                end_dt__gt=start_dt,
                status__in=["scheduled", "completed", "no_show"],
            ).exists()
            if exists:
                ctx["error"] = "Wybrany termin jest zajęty."
                return render(request, "appointments/book.html", ctx)

            patient = request.user.patient
            Appointment.objects.create(
                patient=patient,
                doctor=doctor,
                start_dt=start_dt,
                end_dt=end_dt,
                patient_note=note,
            )
            return redirect("/appointments/")
        except Doctor.DoesNotExist:
            ctx["error"] = "Nieprawidłowy lekarz."
        except Patient.DoesNotExist:
            ctx["error"] = "Tylko pacjent może rezerwować wizyty."
        except Exception as e:
            ctx["error"] = f"Wystąpił błąd: {e}"
    return render(request, "appointments/book.html", ctx)



from django.contrib.auth.models import User
from django.contrib.auth import login
from django.db import transaction

def register_page(request):
    """Rejestracja pacjenta (User + Patient)."""
    ctx = {"error": None, "info": None}
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        first_name = request.POST.get("first_name")
        last_name = request.POST.get("last_name")
        phone = request.POST.get("phone")

        if not all([username, password, first_name, last_name]):
            ctx["error"] = "Wypełnij wszystkie wymagane pola."
            return render(request, "auth/register.html", ctx)

        if User.objects.filter(username=username).exists():
            ctx["error"] = "Taki użytkownik już istnieje."
            return render(request, "auth/register.html", ctx)

        with transaction.atomic():
            user = User.objects.create_user(
                username=username,
                password=password,
                first_name=first_name,
                last_name=last_name,
            )
            from .models import Patient
            Patient.objects.create(user=user, phone=phone)
            login(request, user)
        return redirect("/")
    return render(request, "auth/register.html", ctx)
