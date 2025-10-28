from django.urls import path
from .views_staff import StaffHomeView, DoctorsListView, DoctorAddView, doctor_delete

urlpatterns = [
    path("", StaffHomeView.as_view(), name="staff_home"),
    path("doctors/", DoctorsListView.as_view(), name="staff_doctors_list"),
    path("doctors/add/", DoctorAddView.as_view(), name="staff_doctor_add"),
    path("doctors/<int:pk>/delete/", doctor_delete, name="staff_doctor_delete"),
]
