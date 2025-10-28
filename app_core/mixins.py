from django.contrib.auth.mixins import UserPassesTestMixin
from django.contrib.auth.decorators import user_passes_test
from django.utils.decorators import method_decorator

def is_staff(user):
    return bool(user and user.is_authenticated and user.is_staff)

class StaffRequiredMixin(UserPassesTestMixin):
    login_url = "/staff/login/"
    def test_func(self):
        return is_staff(self.request.user)

def staff_required(view):
    return user_passes_test(is_staff, login_url="/staff/login/")(view)
