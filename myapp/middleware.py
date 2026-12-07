
import time

from django.shortcuts import redirect
from .models import SystemSettings


class AdminAutoLogoutMiddleware:

    TIMEOUT_SECONDS = 15 * 60  # 15 minutes

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):

        if request.session.get("superadmin_logged_in"):

            settings_obj = SystemSettings.objects.filter(pk=1).first()

            if settings_obj and settings_obj.auto_logout:

                current_time = time.time()
                last_activity = request.session.get("admin_last_activity")

                if last_activity:
                    inactive_time = current_time - last_activity

                    if inactive_time >= self.TIMEOUT_SECONDS:
                        request.session.flush()
                        return redirect("login_page")

                request.session["admin_last_activity"] = current_time

            else:
                request.session.pop("admin_last_activity", None)

        response = self.get_response(request)
        return response
