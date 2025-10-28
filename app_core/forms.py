from django import forms
from django.contrib.auth.models import User
from .models import Doctor

class DoctorCreateForm(forms.Form):
    # dane użytkownika
    username = forms.CharField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput)
    first_name = forms.CharField(max_length=150)
    last_name  = forms.CharField(max_length=150)
    # profil lekarza
    license_number = forms.CharField(max_length=50)
    title = forms.CharField(max_length=50, required=False)
    specialization = forms.CharField(max_length=100, required=False)

    def clean_username(self):
        u = self.cleaned_data["username"]
        if User.objects.filter(username=u).exists():
            raise forms.ValidationError("Użytkownik o takiej nazwie już istnieje.")
        return u

    def clean_license_number(self):
        ln = self.cleaned_data["license_number"]
        if Doctor.objects.filter(license_number=ln).exists():
            raise forms.ValidationError("Numer PWZ już istnieje.")
        return ln
