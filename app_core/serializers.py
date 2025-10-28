from django.contrib.auth.models import User
from rest_framework import serializers
from .models import Patient, Doctor, Appointment


class MeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    full_name = serializers.CharField()
    role = serializers.CharField()

    @staticmethod
    def from_user(user: User):
        if hasattr(user, "doctor"):
            role = "doctor"
        elif hasattr(user, "patient"):
            role = "patient"
        elif user.is_staff:
            role = "admin"
        else:
            role = "user"
        return MeSerializer({
            "id": user.id,
            "username": user.username,
            "full_name": user.get_full_name() or user.username,
            "role": role,
        })


class DoctorListSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = Doctor
        fields = ("id", "full_name", "title", "specialization")

    def get_full_name(self, obj: Doctor):
        return obj.user.get_full_name() or obj.user.username


class AppointmentSerializer(serializers.ModelSerializer):
    doctor_name = serializers.SerializerMethodField()
    patient_name = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = (
            "id", "doctor", "doctor_name", "patient", "patient_name",
            "start_dt", "end_dt", "status",
            "patient_note", "doctor_note",
            "created_at", "updated_at",
        )
        read_only_fields = ("created_at", "updated_at")

    def get_doctor_name(self, obj):
        return obj.doctor.user.get_full_name() or obj.doctor.user.username

    def get_patient_name(self, obj):
        return obj.patient.user.get_full_name() or obj.patient.user.username


class AppointmentCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Appointment
        fields = ("doctor", "start_dt", "end_dt", "patient_note")

    def validate(self, attrs):
        start = attrs["start_dt"]
        end = attrs["end_dt"]
        if end <= start:
            raise serializers.ValidationError("end_dt musi być późniejsze niż start_dt")

        # prosta kolizja: identyczny start u lekarza
        doctor = attrs["doctor"]
        exists = Appointment.objects.filter(doctor=doctor, start_dt=start).exists()
        if exists:
            raise serializers.ValidationError("Ten termin jest już zajęty")

        # (opcjonalnie) sprawdź kolizję zakresów:
        overlap = Appointment.objects.filter(
            doctor=doctor,
            start_dt__lt=end,
            end_dt__gt=start,
            status__in=["scheduled", "completed", "no_show"]  # cancelled ignorujemy
        ).exists()
        if overlap:
            raise serializers.ValidationError("Kolizja z inną wizytą w tym zakresie czasu")
        return attrs

    def create(self, validated_data):
        user = self.context["request"].user
        try:
            patient = user.patient
        except Patient.DoesNotExist:
            raise serializers.ValidationError("Tylko pacjent może rezerwować wizyty")
        return Appointment.objects.create(patient=patient, **validated_data)


class AppointmentPatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Appointment
        fields = ("status", "patient_note", "doctor_note")

    def validate(self, attrs):
        user = self.context["request"].user
        inst: Appointment = self.instance

        # Pacjent może anulować swoją przyszłą wizytę lub zmienić notatkę pacjenta
        if hasattr(user, "patient"):
            if inst.patient_id != user.patient.id:
                raise serializers.ValidationError("Brak uprawnień (to nie Twoja wizyta)")
            if "status" in attrs and attrs["status"] != "cancelled":
                raise serializers.ValidationError("Pacjent może jedynie anulować wizytę")
            # opcjonalnie: blokuj anulowanie po starcie
            # if timezone.now() >= inst.start_dt: ...

        # Lekarz może zmienić status/doctor_note swojej wizyty
        if hasattr(user, "doctor"):
            if inst.doctor_id != user.doctor.id:
                raise serializers.ValidationError("Brak uprawnień (to nie Twoja wizyta)")

        # Admin (is_staff) — bez dodatkowych ograniczeń
        return attrs
