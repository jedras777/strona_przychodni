from django.urls import path
from .views import home_page,register_page, doctors_list_page, appointments_list_page, appointment_book_page

urlpatterns = [
    path("", home_page, name="home"),
    path("register/", register_page, name="register"),
    path("doctors/", doctors_list_page, name="doctors_list"),
    path("appointments/", appointments_list_page, name="appointments_list"),
    path("appointments/book/", appointment_book_page, name="appointment_book"),
]
