from .models import (
    GatekeeperPermission,
    AdminProfile,
    AdminNotification,
    HODNotification,
)


def gatekeeper_sidebar_permissions(request):

    allowed_permissions = []

    if request.user.is_authenticated and hasattr(request.user, 'gatekeeper_profile'):

        gatekeeper = request.user.gatekeeper_profile

        permission = GatekeeperPermission.objects.filter(
            gatekeeper=gatekeeper
        ).first()

        if permission:
            allowed_permissions = permission.sidebar_permissions

    return {
        'gatekeeper_sidebar_permissions': allowed_permissions
    }


def admin_topbar(request):

    context = {
        "admin_profile": None,
        "admin_notifications": [],
        "unread_notification_count": 0,
        "hod_notifications": [],
        "unread_hod_notification_count": 0,
    }

    if request.session.get("superadmin_logged_in"):

        profile, created = AdminProfile.objects.get_or_create(pk=1)
        notifications = AdminNotification.objects.all()

        context.update({
            "admin_profile": profile,
            "admin_notifications": notifications[:6],
            "unread_notification_count": notifications.filter(is_read=False).count(),
        })

    elif request.user.is_authenticated and hasattr(request.user, "department_head_profile"):

        hod_profile = request.user.department_head_profile
        hod_notifs = HODNotification.objects.filter(
            department_head=hod_profile
        )

        context.update({
            "hod_notifications": hod_notifs[:6],
            "unread_hod_notification_count": hod_notifs.filter(is_read=False).count(),
        })

    return context