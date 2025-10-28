from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError


class Patient(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='patient')
    phone = models.CharField(max_length=20, blank=True)
    birth_date = models.DateField(null=True, blank=True)
    pesel = models.CharField(max_length=11, unique=True, null=True, blank=True)

    def __str__(self):
        return f"{self.user.get_full_name()} (Pacjent)"


class Doctor(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='doctor')
    license_number = models.CharField(max_length=50, unique=True)
    title = models.CharField(max_length=50, blank=True)
    specialization = models.CharField(max_length=100, blank=True)
    default_slot_minutes = models.PositiveIntegerField(default=20)

    def __str__(self):
        return f"{self.title} {self.user.get_full_name()} ({self.specialization})"


class Appointment(models.Model):
    STATUS_CHOICES = [
        ('scheduled', 'Umówiona'),
        ('cancelled', 'Anulowana'),
        ('completed', 'Zakończona'),
        ('no_show', 'Nieobecny'),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name='appointments')
    doctor = models.ForeignKey(Doctor, on_delete=models.PROTECT, related_name='appointments')

    start_dt = models.DateTimeField()
    end_dt = models.DateTimeField()

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='scheduled')

    patient_note = models.TextField(blank=True)
    doctor_note = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['doctor', 'start_dt'], name='unique_doctor_start'),
            models.CheckConstraint(check=models.Q(end_dt__gt=models.F('start_dt')), name='end_after_start'),
        ]
        ordering = ['start_dt']

    def clean(self):
        """Walidacja na poziomie modelu (np. kolizje, czasy)."""
        if self.end_dt <= self.start_dt:
            raise ValidationError("Czas zakończenia musi być późniejszy niż rozpoczęcia")

    def __str__(self):
        return f"{self.doctor} → {self.patient} ({self.start_dt:%Y-%m-%d %H:%M})"
