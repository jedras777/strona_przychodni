from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.models import User
from django.views import View
from django.db import transaction
from .mixins import StaffRequiredMixin, staff_required
from .forms import DoctorCreateForm
from .models import Doctor

class StaffHomeView(StaffRequiredMixin, View):
    def get(self, request):
        return redirect("staff_doctors_list")

class DoctorsListView(StaffRequiredMixin, View):
    def get(self, request):
        q = request.GET.get("q", "")
        doctors = Doctor.objects.select_related("user").all()
        if q:
            doctors = doctors.filter(user__last_name__icontains=q) | doctors.filter(user__first_name__icontains=q) | doctors.filter(specialization__icontains=q)
        return render(request, "staff/doctors_list.html", {"doctors": doctors, "q": q})

class DoctorAddView(StaffRequiredMixin, View):
    def get(self, request):
        return render(request, "staff/doctor_form.html", {"form": DoctorCreateForm()})

    @transaction.atomic
    def post(self, request):
        form = DoctorCreateForm(request.POST)
        if not form.is_valid():
            return render(request, "staff/doctor_form.html", {"form": form})

        user = User.objects.create_user(
            username=form.cleaned_data["username"],
            password=form.cleaned_data["password"],
            first_name=form.cleaned_data["first_name"],
            last_name=form.cleaned_data["last_name"],
        )
        Doctor.objects.create(
            user=user,
            license_number=form.cleaned_data["license_number"],
            title=form.cleaned_data.get("title",""),
            specialization=form.cleaned_data.get("specialization",""),
        )
        messages.success(request, "Lekarz utworzony.")
        return redirect("staff_doctors_list")

@staff_required
def doctor_delete(request, pk: int):
    doc = get_object_or_404(Doctor, pk=pk)
    if request.method == "POST":
        # Uwaga: nie kasujemy User.is_staff — tu tworzymy zwykłe konto lekarza
        # Jeśli chcesz usunąć też User:
        u = doc.user
        doc.delete()
        # usuń konto użytkownika lekarza (opcjonalnie):
        u.delete()
        messages.success(request, "Lekarz usunięty.")
        return redirect("staff_doctors_list")
    return render(request, "staff/doctor_delete_confirm.html", {"doctor": doc})
