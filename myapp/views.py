from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.utils import timezone

from .models import *
from functools import wraps
from django.contrib.auth.decorators import login_required
from django.contrib.auth import logout
from reportlab.platypus import Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet

from django.views.decorators.http import require_POST

from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.contrib.auth.tokens import default_token_generator

import csv
from io import BytesIO
from xml.sax.saxutils import escape

from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.core.mail import send_mail
from django.urls import reverse

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

from reportlab.lib import colors
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.platypus import (
    SimpleDocTemplate,
    LongTable,
    TableStyle,
    Paragraph,
    Spacer
)

# Create your views here.
import json
from datetime import timedelta
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.shortcuts import render, redirect
from django.contrib import messages
from .models import Gatekeeper

def admin_required(view_func):

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        if request.session.get('superadmin_logged_in'):
            return view_func(request, *args, **kwargs)

       
        return redirect('login_page')

    return wrapper



def gatekeeper_required(view_func):

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        if not request.user.is_authenticated:
            return redirect('login_page')

        try:
            gatekeeper = request.user.gatekeeper_profile
        except Gatekeeper.DoesNotExist:
            return redirect('login_page')

        if gatekeeper.status != 'Active':
            logout(request)
            messages.error(request, "Your account is inactive.")
            return redirect('login_page')

        return view_func(request, *args, **kwargs)

    return wrapper


def module_permission_required(permission_key):

    def decorator(view_func):

        @wraps(view_func)
        def wrapper(request, *args, **kwargs):

            # Admin can access everything
            if request.session.get('superadmin_logged_in'):
                return view_func(request, *args, **kwargs)

            # Check Gatekeeper login
            if not request.user.is_authenticated:
                return redirect('login_page')

            try:
                gatekeeper = request.user.gatekeeper_profile
            except Gatekeeper.DoesNotExist:
                return redirect('login_page')

            # Check active status
            if gatekeeper.status != 'Active':
                logout(request)
                messages.error(request, 'Your account is inactive.')
                return redirect('login_page')

            # Check permission
            permission = GatekeeperPermission.objects.filter(
                gatekeeper=gatekeeper
            ).first()

            if not permission or permission_key not in permission.sidebar_permissions:
                messages.error(request, 'You do not have permission to access this page.')
                return redirect('gatekeeper_dashboard')

            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.shortcuts import render, redirect
from django.contrib import messages
from .models import Gatekeeper

from django.db.models import Q
def login_view(request):

    # Already logged in Admin
    if request.session.get('superadmin_logged_in'):
        return redirect('dashboard_page')

    # Already logged in Gatekeeper or Department Head
    if request.user.is_authenticated:
        if hasattr(request.user, 'gatekeeper_profile'):
            return redirect('gatekeeper_dashboard')
        if hasattr(request.user, 'department_head_profile'):
            return redirect('hod_dashboard')

    if request.method == "POST":

        identifier = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        remember_me = request.POST.get('remember_me')

        if not identifier or not password:
            messages.error(request, "Please fill all fields.")
            return render(request, 'login.html')

        # =================================
        # 1. ADMIN LOGIN (DJANGO USER MODEL)
        # =================================
        admin_user = User.objects.filter(
            Q(email__iexact=identifier) | Q(username__iexact=identifier),
            is_staff=True
        ).first()

        if (
            admin_user
            and not hasattr(admin_user, 'gatekeeper_profile')
            and not hasattr(admin_user, 'department_head_profile')
        ):
            user = authenticate(
                request,
                username=admin_user.username,
                password=password
            )

            if user is None:
                messages.error(request, "Incorrect password.")
                return render(request, 'login.html')

            login(request, user)
            request.session['superadmin_logged_in'] = True
            request.session.set_expiry(1209600 if remember_me else 604800)

            return redirect('dashboard_page')

        # =================================
        # 2. GATEKEEPER / DEPARTMENT HEAD LOGIN
        # =================================
        matched_users = User.objects.filter(
            Q(username__iexact=identifier) | Q(email__iexact=identifier)
        )

        if not matched_users.exists():
            messages.error(request, "Username or Email does not exist.")
            return render(request, 'login.html')

        authenticated_user = None
        for candidate in matched_users:
            auth_check = authenticate(
                request,
                username=candidate.username,
                password=password
            )
            if auth_check is not None:
                authenticated_user = auth_check
                break

        if authenticated_user is None:
            messages.error(request, "Incorrect password.")
            return render(request, 'login.html')

        # Check Department Head Profile
        if hasattr(authenticated_user, 'department_head_profile'):
            hod = authenticated_user.department_head_profile
            if hod.status != 'Active':
                messages.error(request, f"Your HOD account is {hod.status}. Contact Admin.")
                return render(request, 'login.html')

            request.session.pop('superadmin_logged_in', None)
            login(request, authenticated_user)
            request.session.set_expiry(1209600 if remember_me else 604800)
            return redirect('hod_dashboard')

        # Check Gatekeeper Profile
        if hasattr(authenticated_user, 'gatekeeper_profile'):
            gatekeeper = authenticated_user.gatekeeper_profile
            if gatekeeper.status != 'Active':
                messages.error(request, f"Your account is {gatekeeper.status}. Contact Admin.")
                return render(request, 'login.html')

            request.session.pop('superadmin_logged_in', None)
            login(request, authenticated_user)
            request.session.set_expiry(1209600 if remember_me else 604800)
            return redirect('gatekeeper_dashboard')

        messages.error(request, "No active role profile found for this account.")
        return render(request, 'login.html')

    return render(request, 'login.html')




from django.contrib.auth.decorators import login_required



from django.utils import timezone
from django.db.models import Count
from django.contrib.auth.decorators import login_required


@login_required(login_url='login_page')
@gatekeeper_required
def gatekeeper_dashboard(request):

    try:
        gatekeeper = request.user.gatekeeper_profile

    except Gatekeeper.DoesNotExist:
        return redirect('login_page')

    if gatekeeper.status != 'Active':
        logout(request)
        messages.error(request, 'Your account is inactive.')
        return redirect('login_page')

    today = timezone.localdate()

    visitors = Visitor.objects.all()

    # =========================
    # TOTAL VISITOR STATISTICS
    # =========================

    total_visitors = visitors.count()

    total_checked_in = visitors.filter(
        status='Inside'
    ).count()

    total_checked_out = visitors.filter(
        status='Checked Out'
    ).count()

    # =========================
    # TODAY VISITOR STATISTICS
    # =========================

    today_visitors = visitors.filter(
        visit_date=today
    ).count()

    today_checked_in = visitors.filter(
        visit_date=today,
        status='Inside'
    ).count()

    today_checked_out = visitors.filter(
        visit_date=today,
        status='Checked Out'
    ).count()

    # =========================
    # RECENT VISITORS
    # =========================

    recent_visitors = visitors.select_related(
        'visitor_type',
        'employee'
    ).order_by(
        '-visit_date',
        '-entry_time'
    )[:5]

    context = {
        'gatekeeper': gatekeeper,

        # Total statistics
        'total_visitors': total_visitors,
        'total_checked_in': total_checked_in,
        'total_checked_out': total_checked_out,

        # Today's statistics
        'today_visitors': today_visitors,
        'today_checked_in': today_checked_in,
        'today_checked_out': today_checked_out,

        'recent_visitors': recent_visitors,
    }

    return render(
        request,
        'gatekeeper_dashboard.html',
        context
    )


def logout_view(request):

    # Clear Admin session
    request.session.pop('superadmin_logged_in', None)

    # Logout Django User (Gatekeeper)
    logout(request)

    # Clear complete session
    request.session.flush()

    messages.success(request, 'You have been logged out successfully.')

    return redirect('login_page')


@admin_required
def admin_dashboard_view(request):

    today = timezone.localdate()

    # Dashboard date filter: 7 or 30 days
    try:
        days = int(request.GET.get('days', 7))
    except (ValueError, TypeError):
        days = 7

    if days not in [7, 30]:
        days = 7

    start_date = today - timedelta(days=days - 1)

    visitors = Visitor.objects.all()

    # =========================
    # VISITOR STATISTICS
    # =========================

    total_visitors = visitors.count()

    today_visitors = visitors.filter(
        visit_date=today
    ).count()

    currently_inside = visitors.filter(
        status='Inside'
    ).count()

    checked_out = visitors.filter(
        status='Checked Out'
    ).count()
    
    
    # Today's Checked In
    today_checked_in = visitors.filter(
        visit_date=today,
        status='Inside'
    ).count()

    # Total Checked In (currently inside)
    total_checked_in = visitors.filter(
        status='Inside'
    ).count()

    # Today's Checked Out
    today_checked_out = visitors.filter(
        visit_date=today,
        status='Checked Out'
    ).count()

    # Total Checked Out
    total_checked_out = visitors.filter(
        status='Checked Out'
    ).count()


    # Previous day comparison
    yesterday = today - timedelta(days=1)

    yesterday_visitors = visitors.filter(
        visit_date=yesterday
    ).count()

    # =========================
    # ORGANIZATION STATISTICS
    # =========================

    total_employees = Employee.objects.count()

    active_employees = Employee.objects.filter(
        status='Active'
    ).count()

    total_gatekeepers = Gatekeeper.objects.count()

    active_gatekeepers = Gatekeeper.objects.filter(
        status='Active'
    ).count()

    total_visitor_types = VisitorType.objects.count()

    total_departments = Department.objects.count()

    total_designations = Designation.objects.count()

    # Distinct gates assigned to Gatekeepers
    total_assigned_gates = (
        Gatekeeper.objects
        .exclude(assigned_gate__isnull=True)
        .exclude(assigned_gate='')
        .values('assigned_gate')
        .distinct()
        .count()
    )

    # =========================
    # VISITOR TREND CHART
    # =========================

    trend_data = visitors.filter(
        visit_date__range=[start_date, today]
    ).values('visit_date').annotate(
        total=Count('id')
    ).order_by('visit_date')

    trend_map = {
        item['visit_date']: item['total']
        for item in trend_data
    }

    trend_labels = []
    trend_counts = []

    for i in range(days):
        current_date = start_date + timedelta(days=i)

        trend_labels.append(current_date.strftime('%d %b'))
        trend_counts.append(trend_map.get(current_date, 0))

    # =========================
    # VISITOR TYPE CHART
    # =========================

    visitor_type_data = visitors.values(
        'visitor_type__visitor_type_name'
    ).annotate(
        total=Count('id')
    ).order_by('-total')

    visitor_type_labels = [
        item['visitor_type__visitor_type_name'] or 'Unknown'
        for item in visitor_type_data
    ]

    visitor_type_counts = [
        item['total']
        for item in visitor_type_data
    ]

    # =========================
    # DEPARTMENT-WISE VISITORS
    # =========================

    department_data = visitors.values(
        'employee__department__department_name'
    ).annotate(
        total=Count('id')
    ).order_by('-total')

    department_labels = [
        item['employee__department__department_name'] or 'Unassigned'
        for item in department_data
    ]

    department_counts = [
        item['total']
        for item in department_data
    ]

    # =========================
    # TOP EMPLOYEES RECEIVING VISITORS
    # =========================

    employee_data = visitors.values(
        'employee__employee_name'
    ).annotate(
        total=Count('id')
    ).order_by('-total')[:5]

    employee_labels = [
        item['employee__employee_name'] or 'Unknown'
        for item in employee_data
    ]

    employee_counts = [
        item['total']
        for item in employee_data
    ]

    # =========================
    # RECENT VISITORS
    # =========================

    recent_visitors = visitors.select_related(
        'visitor_type',
        'employee'
    ).order_by('-visit_date', '-entry_time')[:5]

    context = {

        # Visitor statistics
        'total_visitors': total_visitors,
        'today_visitors': today_visitors,
        'currently_inside': currently_inside,
        'checked_out': checked_out,
        'yesterday_visitors': yesterday_visitors,
        
        'today_checked_in': today_checked_in,
        'total_checked_in': total_checked_in,
        'today_checked_out': today_checked_out,
        'total_checked_out': total_checked_out,


        # Organization statistics
        'total_employees': total_employees,
        'active_employees': active_employees,
        'total_gatekeepers': total_gatekeepers,
        'active_gatekeepers': active_gatekeepers,
        'total_visitor_types': total_visitor_types,
        'total_departments': total_departments,
        'total_designations': total_designations,
        'total_assigned_gates': total_assigned_gates,

        # Chart data
        'trend_labels': json.dumps(trend_labels),
        'trend_counts': json.dumps(trend_counts),

        'visitor_type_labels': json.dumps(visitor_type_labels),
        'visitor_type_counts': json.dumps(visitor_type_counts),

        'department_labels': json.dumps(department_labels),
        'department_counts': json.dumps(department_counts),

        'employee_labels': json.dumps(employee_labels),
        'employee_counts': json.dumps(employee_counts),

        # Recent visitors
        'recent_visitors': recent_visitors,

        # Filter
        'selected_days': days,
    }

    return render(request, 'admin_dashboard.html', context)


from django.db.models import Count
from .models import Visitor




@module_permission_required('visitor_list')
def visitor_list(request):

    all_visitors = Visitor.objects.select_related(
        'visitor_type',
        'employee',
        'employee__department'
    ).all()

    status_filter = request.GET.get('status', '').strip().lower()

    visitors = all_visitors
    if status_filter == 'inside':
        visitors = visitors.filter(status='Inside', approval_status='Approved')
    elif status_filter == 'checked out':
        visitors = visitors.filter(status='Checked Out', approval_status='Approved')
    elif status_filter == 'rejected':
        visitors = visitors.filter(approval_status='Rejected')
    elif status_filter == 'waiting':
        visitors = visitors.filter(approval_status='Pending')
    elif status_filter == 'pending':
        visitors = visitors.filter(approval_status='Approved', status='Pending')

    # Statistics
    inside_visitors = all_visitors.filter(
        status='Inside',
        approval_status='Approved'
    ).count()

    checked_out_visitors = all_visitors.filter(
        status='Checked Out',
        approval_status='Approved'
    ).count()

    rejected_visitors = all_visitors.filter(
        approval_status='Rejected'
    ).count()

    waiting_approval_visitors = all_visitors.filter(
        approval_status='Pending'
    ).count()

    pending_checkin_visitors = all_visitors.filter(
        approval_status='Approved',
        status='Pending'
    ).count()

    context = {
        'visitors': visitors,
        'inside_visitors': inside_visitors,
        'checked_out_visitors': checked_out_visitors,
        'rejected_visitors': rejected_visitors,
        'waiting_approval_visitors': waiting_approval_visitors,
        'pending_checkin_visitors': pending_checkin_visitors,
        'pending_visitors': waiting_approval_visitors,  # backward compatibility
        'selected_status': status_filter,
    }

    return render(request, 'visitor_list.html', context)

@login_required(login_url='login_page')
@require_POST
def mark_hod_notifications_read(request):

    try:
        hod = request.user.department_head_profile
        HODNotification.objects.filter(
            department_head=hod,
            is_read=False
        ).update(is_read=True)
    except DepartmentHead.DoesNotExist:
        pass

    next_url = request.POST.get('next') or 'hod_dashboard'
    return redirect(next_url)

@module_permission_required('add_visitor')
def add_visitor(request):

    if request.method == 'POST':

        visitor_name = request.POST.get('visitor_name')
        mobile = request.POST.get('mobile')
        email = request.POST.get('email')
        visitor_type_id = request.POST.get('visitor_type')
        address = request.POST.get('address')
        employee_id = request.POST.get('employee')
        purpose = request.POST.get('purpose')
        expected_exit_time = request.POST.get('expected_exit_time')
        vehicle_number = request.POST.get('vehicle_number')

        # Check whether logged-in user is Admin or Gatekeeper
        is_admin = request.session.get('superadmin_logged_in', False)

        try:
            settings_obj = SystemSettings.objects.filter(pk=1).first()

            default_status = (
                settings_obj.default_visitor_status
                if settings_obj else "Inside"
            )

            if default_status not in ["Inside", "Checked Out"]:
                default_status = "Inside"

            # Admin vs Gatekeeper initial status & approved_by
            if is_admin:
                admin_profile = AdminProfile.objects.filter(pk=1).first()
                admin_name = admin_profile.name if admin_profile else "Administrator"
                approval_status = "Approved"
                visitor_status = default_status
                approved_by = f"{admin_name} (Admin)"
                approved_at = timezone.now()
            else:
                approval_status = "Pending"
                visitor_status = "Waiting for Approval"
                approved_by = None
                approved_at = None

            visitor = Visitor.objects.create(
                visitor_name=visitor_name,
                mobile=mobile,
                email=email or None,
                visitor_type_id=visitor_type_id,
                address=address or None,
                employee_id=employee_id,
                purpose=purpose,
                visit_date=timezone.localdate(),
                entry_time=timezone.localtime().time().replace(
                    microsecond=0
                ),
                expected_exit_time=expected_exit_time or None,
                vehicle_number=vehicle_number or None,
                status=visitor_status,
                approval_status=approval_status,
                approved_by=approved_by,
                approved_at=approved_at
            )

            # Admin & HOD notification when Gatekeeper creates visitor entry
            if not is_admin:
                AdminNotification.objects.create(
                    title="Visitor Approval Required",
                    message=(
                        f"{visitor.visitor_name} is waiting to meet "
                        f"{visitor.employee.employee_name} ({visitor.employee.department.department_name})."
                    )
                )

                # Check if employee's department has an active HOD
                dept_hod = DepartmentHead.objects.filter(
                    department=visitor.employee.department,
                    status='Active'
                ).first()

                if dept_hod:
                    HODNotification.objects.create(
                        department_head=dept_hod,
                        title="New Visitor Approval Request",
                        message=(
                            f"{visitor.visitor_name} ({visitor.purpose}) is waiting at the gate "
                            f"to meet {visitor.employee.employee_name}."
                        )
                    )

                messages.success(
                    request,
                    "Visitor request submitted. Sent to Admin and Department Head for approval."
                )

            else:
                if settings_obj and settings_obj.notify_new_visitor:
                    AdminNotification.objects.create(
                        title="New Visitor Registered",
                        message=(
                            f"{visitor.visitor_name} has been registered successfully."
                        )
                    )

                if settings_obj and settings_obj.notify_checkin and visitor.status == "Inside":
                    AdminNotification.objects.create(
                        title="Visitor Check-in",
                        message=f"{visitor.visitor_name} has checked in."
                    )

                messages.success(
                    request,
                    "Visitor registered successfully!"
                )

            return redirect('visitor_list')

        except (
            ValueError,
            TypeError,
            VisitorType.DoesNotExist,
            Employee.DoesNotExist
        ):
            messages.error(
                request,
                "Please enter valid visitor details."
            )
            return redirect('add_visitor')

    visitor_types = VisitorType.objects.filter(status='Active')
    employees = Employee.objects.filter(status='Active')

    context = {
        'visitor_types': visitor_types,
        'employees': employees,
        'today': timezone.localdate()
    }

    return render(request, 'add_visitor.html', context)
# ==================================
# PENDING VISITOR APPROVAL LIST
# ==================================

@admin_required
def pending_visitor_approvals(request):

    pending_visitors = Visitor.objects.filter(
        approval_status='Pending'
    ).select_related(
        'visitor_type',
        'employee'
    ).order_by('-created_at')

    context = {
        'pending_visitors': pending_visitors,
        'total_pending': pending_visitors.count()
    }

    return render(
        request,
        'pending_visitor_approvals.html',
        context
    )


# ==================================
# APPROVE VISITOR
# ==================================

@admin_required
def approve_visitor(request, visitor_id):

    if request.method == 'POST':

        visitor = get_object_or_404(
            Visitor,
            id=visitor_id,
            approval_status='Pending'
        )

        admin_profile = AdminProfile.objects.filter(pk=1).first()
        admin_name = admin_profile.name if admin_profile else "Administrator"

        visitor.approval_status = 'Approved'
        visitor.approved_by = f"{admin_name} (Admin)"
        visitor.approved_at = timezone.now()

        # Approve hone ke baad status 'Pending' rahega jab tak Gatekeeper Mark In na kare
        visitor.status = 'Pending'
        visitor.save()

        settings_obj = SystemSettings.objects.filter(pk=1).first()

        if settings_obj and settings_obj.notify_checkin:
            AdminNotification.objects.create(
                title="Visitor Approved",
                message=f"{visitor.visitor_name} has been approved by {admin_name}. Waiting for gate check-in."
            )

        messages.success(
            request,
            f"{visitor.visitor_name} approved! Gatekeeper can now Mark In."
        )

    return redirect('pending_visitor_approvals')

# ==================================
# REJECT VISITOR
# ==================================

@admin_required
def reject_visitor(request, visitor_id):

    if request.method == 'POST':

        visitor = get_object_or_404(
            Visitor,
            id=visitor_id,
            approval_status='Pending'
        )

        rejection_reason = request.POST.get(
            'rejection_reason',
            ''
        ).strip()

        visitor.approval_status = 'Rejected'
        visitor.rejection_reason = rejection_reason
        visitor.save(
            update_fields=[
                'approval_status',
                'rejection_reason'
            ]
        )

        AdminNotification.objects.create(
            title="Visitor Request Rejected",
            message=f"{visitor.visitor_name}'s visitor request was rejected."
        )

        messages.warning(
            request,f"{visitor.visitor_name}'s request has been rejected.")

    return redirect('pending_visitor_approvals')
    
def mark_out_visitor(request, visitor_id):

    if request.method == 'POST':

        visitor = get_object_or_404(Visitor, id=visitor_id)

        if visitor.status == 'Inside':

            visitor.exit_time = timezone.localtime().time().replace(
                microsecond=0
            )

            visitor.status = 'Checked Out'

            visitor.save(update_fields=['exit_time', 'status'])

            
            settings_obj = SystemSettings.objects.filter(pk=1).first()

            if settings_obj and settings_obj.notify_checkout:
                AdminNotification.objects.create(
                    title="Visitor Checked Out",
                    message=f"{visitor.visitor_name} has checked out."
                )


            messages.success(
                request,
                f'{visitor.visitor_name} marked out successfully!'
            )

        else:
            messages.warning(
                request,
                'This visitor has already been checked out.'
            )

    return redirect('visitor_list')


def view_visitor(request, visitor_id):

    visitor = get_object_or_404(
        Visitor.objects.select_related('visitor_type', 'employee'),
        id=visitor_id
    )

    return render(request, 'view_visitor.html', {
        'visitor': visitor
    })
    
def delete_visitor(request, visitor_id):

    if request.method == 'POST':

        visitor = get_object_or_404(Visitor, id=visitor_id)

        visitor_name = visitor.visitor_name

        visitor.delete()

        messages.success(
            request,
            f'{visitor_name} deleted successfully!'
        )

    return redirect('visitor_list')

@module_permission_required('employees')
def employee_view(request):

    if request.method == 'POST':

        action = request.POST.get('action')

        # ==============================
        # ADD EMPLOYEE
        # ==============================
        if action == 'add':

            employee_id = request.POST.get('employee_id', '').strip()
            email = request.POST.get('email', '').strip().lower()
            department_id = request.POST.get('department')
            designation_id = request.POST.get('designation')
            status = request.POST.get('status', 'Active')

            designation_obj = Designation.objects.filter(id=designation_id).first()
            desig_lower = designation_obj.designation_name.lower() if designation_obj else ''

            is_gatekeeper = 'gatekeeper' in desig_lower
            is_hod = ('department head' in desig_lower) or ('hod' in desig_lower)

            if Employee.objects.filter(employee_id=employee_id).exists():
                messages.error(request, 'Employee ID already exists.')
                return redirect('employee_list')

            if Employee.objects.filter(email=email).exists():
                messages.error(request, 'Email already exists.')
                return redirect('employee_list')

            if is_hod and DepartmentHead.objects.filter(department_id=department_id, status='Active').exists():
                messages.error(request, 'This department already has an active Department Head.')
                return redirect('employee_list')

            if is_gatekeeper or is_hod:
                username = request.POST.get('username', '').strip()
                password = request.POST.get('password', '')
                confirm_password = request.POST.get('confirm_password', '')

                if not username or not password or not confirm_password:
                    messages.error(request, 'Username and password are required for this designation.')
                    return redirect('employee_list')

                if password != confirm_password:
                    messages.error(request, 'Passwords do not match.')
                    return redirect('employee_list')

                if len(password) < 8:
                    messages.error(request, 'Password must be at least 8 characters.')
                    return redirect('employee_list')

                if User.objects.filter(username__iexact=username).exists():
                    messages.error(request, 'Username already exists.')
                    return redirect('employee_list')

                if User.objects.filter(email__iexact=email).exists():
                    messages.error(request, 'Email is already linked to another login account.')
                    return redirect('employee_list')

            employee = Employee.objects.create(
                employee_name=request.POST.get('employee_name', '').strip(),
                employee_id=employee_id,
                email=email,
                mobile=request.POST.get('mobile', '').strip(),
                department_id=department_id,
                designation_id=designation_id,
                joining_date=request.POST.get('joining_date'),
                status=status,
                address=request.POST.get('address'),
                photo=request.FILES.get('photo')
            )

            if is_gatekeeper:
                assigned_gate = request.POST.get('assigned_gate', 'Main Gate').strip()
                shift = request.POST.get('shift', 'Morning')
                gender = request.POST.get('gender', 'Male')
                try:
                    user = User.objects.create_user(
                        username=username,
                        email=email,
                        password=password
                    )
                    Gatekeeper.objects.create(
                        user=user,
                        employee_profile=employee,
                        name=employee.employee_name,
                        employee_id=employee.employee_id,
                        mobile=employee.mobile,
                        email=employee.email,
                        gender=gender,
                        assigned_gate=assigned_gate or 'Main Gate',
                        shift=shift,
                        joining_date=employee.joining_date,
                        address=employee.address,
                        status=employee.status,
                        photo=employee.photo
                    )
                except Exception:
                    employee.delete()
                    if 'user' in locals() and user.pk:
                        user.delete()
                    messages.error(request, 'Unable to create Gatekeeper login account.')
                    return redirect('employee_list')

            elif is_hod:
                try:
                    user = User.objects.create_user(
                        username=username,
                        email=email,
                        password=password
                    )
                    DepartmentHead.objects.update_or_create(
                        department_id=department_id,
                        defaults={
                            'user': user,
                            'employee': employee,
                            'status': employee.status,
                        }
                    )
                except Exception:
                    employee.delete()
                    if 'user' in locals() and user.pk:
                        user.delete()
                    messages.error(request, 'Unable to create Department Head login account.')
                    return redirect('employee_list')

            messages.success(request, 'Employee added successfully.')

        # ==============================
        # EDIT EMPLOYEE
        # ==============================
        elif action == 'edit':

            employee_pk = request.POST.get('employee_pk')
            employee = get_object_or_404(Employee, id=employee_pk)

            new_emp_id = request.POST.get('employee_id', '').strip()
            new_email = request.POST.get('email', '').strip().lower()
            department_id = request.POST.get('department')
            designation_id = request.POST.get('designation')
            status = request.POST.get('status', 'Active')

            designation_obj = Designation.objects.filter(id=designation_id).first()
            desig_lower = designation_obj.designation_name.lower() if designation_obj else ''

            is_gatekeeper = 'gatekeeper' in desig_lower
            is_hod = ('department head' in desig_lower) or ('hod' in desig_lower)

            if Employee.objects.filter(employee_id=new_emp_id).exclude(id=employee.id).exists():
                messages.error(request, 'Employee ID already exists.')
                return redirect('employee_list')

            if Employee.objects.filter(email=new_email).exclude(id=employee.id).exists():
                messages.error(request, 'Email already exists.')
                return redirect('employee_list')

            if is_hod and DepartmentHead.objects.filter(department_id=department_id, status='Active').exclude(employee=employee).exists():
                messages.error(request, 'This department already has another active Department Head.')
                return redirect('employee_list')

            gk_profile = getattr(employee, 'gatekeeper_account', None)
            hod_profile = employee.headed_departments.first()

            if is_gatekeeper or is_hod:
                username = request.POST.get('username', '').strip()
                new_password = request.POST.get('password', '')
                confirm_password = request.POST.get('confirm_password', '')

                if not username:
                    messages.error(request, 'Username is required for this designation.')
                    return redirect('employee_list')

                existing_user = None
                if is_gatekeeper and gk_profile and gk_profile.user:
                    existing_user = gk_profile.user
                elif is_hod and hod_profile and hod_profile.user:
                    existing_user = hod_profile.user

                existing_user_id = existing_user.id if existing_user else None

                if User.objects.filter(username__iexact=username).exclude(id=existing_user_id).exists():
                    messages.error(request, 'Username already exists.')
                    return redirect('employee_list')

                if not existing_user and (not new_password or not confirm_password):
                    messages.error(request, 'Password is required when assigning this designation.')
                    return redirect('employee_list')

                if new_password or confirm_password:
                    if new_password != confirm_password:
                        messages.error(request, 'Passwords do not match.')
                        return redirect('employee_list')
                    if len(new_password) < 8:
                        messages.error(request, 'Password must be at least 8 characters.')
                        return redirect('employee_list')

            employee.employee_name = request.POST.get('employee_name', '').strip()
            employee.employee_id = new_emp_id
            employee.email = new_email
            employee.mobile = request.POST.get('mobile', '').strip()
            employee.department_id = department_id
            employee.designation_id = designation_id
            employee.joining_date = request.POST.get('joining_date')
            employee.status = status
            employee.address = request.POST.get('address')

            if request.FILES.get('photo'):
                employee.photo = request.FILES.get('photo')

            employee.save()

            if is_gatekeeper:
                assigned_gate = request.POST.get('assigned_gate', 'Main Gate').strip()
                shift = request.POST.get('shift', 'Morning')
                gender = request.POST.get('gender', 'Male')

                if gk_profile and gk_profile.user:
                    user = gk_profile.user
                    user.username = username
                    user.email = new_email
                    if new_password:
                        user.set_password(new_password)
                    user.save()
                else:
                    user = User.objects.create_user(
                        username=username,
                        email=new_email,
                        password=new_password
                    )

                Gatekeeper.objects.update_or_create(
                    employee_profile=employee,
                    defaults={
                        'user': user,
                        'name': employee.employee_name,
                        'employee_id': employee.employee_id,
                        'mobile': employee.mobile,
                        'email': employee.email,
                        'gender': gender,
                        'assigned_gate': assigned_gate or 'Main Gate',
                        'shift': shift,
                        'joining_date': employee.joining_date,
                        'address': employee.address,
                        'status': employee.status,
                        'photo': employee.photo,
                    }
                )
            elif gk_profile:
                gk_profile.status = 'Inactive'
                gk_profile.save(update_fields=['status'])

            if is_hod:
                if hod_profile and hod_profile.user:
                    user = hod_profile.user
                    user.username = username
                    user.email = new_email
                    if new_password:
                        user.set_password(new_password)
                    user.save()
                else:
                    user = User.objects.create_user(
                        username=username,
                        email=new_email,
                        password=new_password
                    )

                # Agar department change hua hai toh purana HOD record clean karein
                DepartmentHead.objects.filter(employee=employee).exclude(department_id=department_id).delete()

                DepartmentHead.objects.update_or_create(
                    department_id=department_id,
                    defaults={
                        'user': user,
                        'employee': employee,
                        'status': employee.status,
                    }
                )
            elif hod_profile:
                hod_profile.status = 'Inactive'
                hod_profile.save(update_fields=['status'])

            messages.success(request, 'Employee updated successfully.')

        # ==============================
        # DELETE EMPLOYEE
        # ==============================
        elif action == 'delete':

            employee_pk = request.POST.get('employee_pk')
            employee = get_object_or_404(Employee, id=employee_pk)

            gk_profile = getattr(employee, 'gatekeeper_account', None)
            if gk_profile and gk_profile.user:
                gk_profile.user.delete()

            hod_profile = employee.headed_departments.first()
            if hod_profile and hod_profile.user:
                hod_profile.user.delete()

            employee.delete()
            messages.success(request, 'Employee deleted successfully.')

        return redirect('employee_list')

    # EMPLOYEE LIST
    employees = Employee.objects.select_related(
        'department', 'designation', 'gatekeeper_account', 'gatekeeper_account__user'
    ).prefetch_related(
        'headed_departments__department', 'headed_departments__user'
    ).all()

    departments = Department.objects.filter(status='Active')
    designations = Designation.objects.filter(status='Active')

    context = {
        'employees': employees,
        'departments': departments,
        'designations': designations,
        'total_employees': employees.count(),
        'active_employees': employees.filter(status='Active').count(),
        'inactive_employees': employees.filter(status='Inactive').count(),
    }

    return render(request, 'employee_list.html', context)

def export_employees(request, file_format):

    employees = Employee.objects.select_related(
        'department',
        'designation'
    ).order_by('employee_id')

    headers = [
        'Employee ID',
        'Employee Name',
        'Email',
        'Mobile',
        'Department',
        'Designation',
        'Joining Date',
        'Status',
        'Address'
    ]

    rows = []

    for employee in employees:
        rows.append([
            employee.employee_id,
            employee.employee_name,
            employee.email,
            employee.mobile,
            employee.department.department_name,
            employee.designation.designation_name,
            employee.joining_date.strftime('%d-%m-%Y'),
            employee.status,
            employee.address or ''
        ])

    # CSV EXPORT
    if file_format == 'csv':

        response = HttpResponse(
            content_type='text/csv; charset=utf-8'
        )

        response['Content-Disposition'] = (
            'attachment; filename="employees.csv"'
        )

        response.write('\ufeff')

        writer = csv.writer(response)
        writer.writerow(headers)
        writer.writerows(rows)

        return response

    # EXCEL EXPORT
    elif file_format == 'excel':

        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = 'Employees'

        worksheet.append(headers)

        for row in rows:
            worksheet.append(row)

        # Header styling
        for cell in worksheet[1]:
            cell.font = cell.font.copy(
                bold=True,
                color='FFFFFF'
            )
            cell.fill = __import__('openpyxl').styles.PatternFill(
                fill_type='solid',
                fgColor='1677D2'
            )

        # Column widths
        widths = [15, 22, 30, 16, 22, 22, 16, 12, 30]

        for index, width in enumerate(widths, start=1):
            worksheet.column_dimensions[
                worksheet.cell(row=1, column=index).column_letter
            ].width = width

        worksheet.freeze_panes = 'A2'
        worksheet.auto_filter.ref = worksheet.dimensions

        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )

        response['Content-Disposition'] = (
            'attachment; filename="employees.xlsx"'
        )

        workbook.save(response)

        return response

    # PDF EXPORT
    elif file_format == 'pdf':

        buffer = BytesIO()

        document = SimpleDocTemplate(
            buffer,
            pagesize=landscape(A4),
            rightMargin=20,
            leftMargin=20,
            topMargin=25,
            bottomMargin=25
        )

        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            'EmployeeTitle',
            parent=styles['Title'],
            alignment=TA_CENTER,
            textColor=colors.HexColor('#1677D2'),
            fontSize=18,
            spaceAfter=15
        )

        elements = [
            Paragraph('VisitorDesk - Employee Report', title_style),
            Spacer(1, 10)
        ]

        pdf_data = [[
            'Employee ID', 'Name', 'Email', 'Mobile',
            'Department', 'Designation', 'Joining Date',
            'Status', 'Address'
        ]]

        for row in rows:
            pdf_data.append([
                Paragraph(str(value), styles['BodyText'])
                for value in row
            ])

        table = Table(
            pdf_data,
            repeatRows=1,
            colWidths=[65, 80, 115, 65, 85, 85, 65, 45, 100]
        )

        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1677D2')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 7),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [
                colors.white,
                colors.HexColor('#F2F6FA')
            ]),
            ('TOPPADDING', (0, 0), (-1, -1), 7),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
        ]))

        elements.append(table)
        document.build(elements)

        pdf = buffer.getvalue()
        buffer.close()

        response = HttpResponse(
            pdf,
            content_type='application/pdf'
        )

        response['Content-Disposition'] = (
            'attachment; filename="employees.pdf"'
        )

        return response

    return HttpResponse('Invalid export format', status=400)

def get_designations(request):

    department_id = request.GET.get('department_id')

    if not department_id:
        return JsonResponse([], safe=False)

    designations = Designation.objects.filter(
        department_id=department_id,
        status='Active'
    ).values('id', 'designation_name')

    return JsonResponse(list(designations), safe=False)


def gatekeeper_view(request):

    if request.method == 'POST':

        action = request.POST.get('action')

        # ==============================
        # ADD GATEKEEPER
        # ==============================
        if action == 'add':

            employee_id = request.POST.get('employee_id')
            name = request.POST.get('name', '').strip()
            email = request.POST.get('email', '').strip().lower()

            password = request.POST.get('password', '')
            confirm_password = request.POST.get('confirm_password', '')

            # Check Employee ID
            if Gatekeeper.objects.filter(employee_id=employee_id).exists():

                messages.error(request, 'Employee ID already exists.')

            else:

                # Validate Password
                if not password or not confirm_password:

                    messages.error(request, 'Please enter password.')

                    return redirect('gatekeepers_page')

                elif password != confirm_password:

                    messages.error(request, 'Passwords do not match.')

                    return redirect('gatekeepers_page')

                elif len(password) < 8:

                    messages.error(request, 'Password must be at least 8 characters.')

                    return redirect('gatekeepers_page')

                else:

                    # Automatic Username
                    username = email if email else name

                    # Check Username
                    if User.objects.filter(username__iexact=username).exists():

                        messages.error(request, 'Username already exists.')

                    else:

                        try:

                            # Create Django User
                            user = User.objects.create_user(
                                username=username,
                                email=email,
                                password=password
                            )

                            # Create Gatekeeper Profile
                            gatekeeper = Gatekeeper.objects.create(
                                user=user,
                                name=name,
                                employee_id=employee_id,
                                mobile=request.POST.get('mobile'),
                                email=email,
                                gender=request.POST.get('gender'),
                                assigned_gate='Main Gate',
                                shift=request.POST.get('shift'),
                                joining_date=request.POST.get('joining_date'),
                                address=request.POST.get('address'),
                                status=request.POST.get('status'),
                                photo=request.FILES.get('photo'),
                            )

                            messages.success(
                                request,
                                'Gatekeeper added successfully. Login account created.'
                            )

                        except Exception:
                            # Remove created account if profile creation fails
                            if 'user' in locals() and user.pk:
                                user.delete()

                            messages.error(
                                request,
                                'Unable to create Gatekeeper account.'
                            )

        # ==============================
        # EDIT GATEKEEPER
        # ==============================
        
        elif action == 'edit':

            gatekeeper_id = request.POST.get('gatekeeper_id')

            gatekeeper = get_object_or_404(
                Gatekeeper,
                id=gatekeeper_id
            )

            employee_id = request.POST.get('employee_id')

            if Gatekeeper.objects.filter(
                employee_id=employee_id
            ).exclude(id=gatekeeper.id).exists():

                messages.error(request, 'Employee ID already exists.')

            else:

                new_password = request.POST.get('new_password', '')
                confirm_new_password = request.POST.get('confirm_new_password', '')

                # Password validation
                if new_password or confirm_new_password:

                    if not new_password or not confirm_new_password:
                        messages.error(
                            request,
                            'Please fill both password fields.'
                        )
                        return redirect('gatekeepers_page')

                    elif new_password != confirm_new_password:
                        messages.error(
                            request,
                            'New passwords do not match.'
                        )
                        return redirect('gatekeepers_page')

                    elif len(new_password) < 8:
                        messages.error(
                            request,
                            'Password must be at least 8 characters.'
                        )
                        return redirect('gatekeepers_page')

                    elif not gatekeeper.user:
                        messages.error(
                            request,
                            'Login account not found for this Gatekeeper.'
                        )
                        return redirect('gatekeepers_page')

                    else:
                        gatekeeper.user.set_password(new_password)
                        gatekeeper.user.save()

                # Update Gatekeeper Details
                gatekeeper.name = request.POST.get('name')
                gatekeeper.employee_id = employee_id
                gatekeeper.mobile = request.POST.get('mobile')
                gatekeeper.email = request.POST.get('email')
                gatekeeper.gender = request.POST.get('gender')
                gatekeeper.assigned_gate = 'Main Gate'
                gatekeeper.shift = request.POST.get('shift')
                gatekeeper.joining_date = request.POST.get('joining_date')
                gatekeeper.address = request.POST.get('address')
                gatekeeper.status = request.POST.get('status')

                if request.FILES.get('photo'):
                    gatekeeper.photo = request.FILES.get('photo')

                gatekeeper.save()

                messages.success(
                    request,
                    'Gatekeeper details updated successfully.'
                )


        # ==============================
        # DELETE GATEKEEPER
        # ==============================
        elif action == 'delete':

            gatekeeper_id = request.POST.get('gatekeeper_id')

            gatekeeper = get_object_or_404(
                Gatekeeper,
                id=gatekeeper_id
            )

            gatekeeper.delete()

            messages.success(request, 'Gatekeeper deleted successfully.')

        return redirect('gatekeepers_page')

    # ==============================
    # GATEKEEPER LIST
    # ==============================

    gatekeepers = Gatekeeper.objects.all()

    context = {
        'gatekeepers': gatekeepers,
        'total_gatekeepers': gatekeepers.count(),
        'active_gatekeepers': gatekeepers.filter(status='Active').count(),
        'inactive_gatekeepers': gatekeepers.filter(status='Inactive').count(),
    }

    return render(request, 'gatekeeper_list.html', context)


def master_view(request):

    if request.method == 'POST':

        action = request.POST.get('action')

        # ADD VISITOR TYPE
        if action == 'add':

            name = request.POST.get('visitor_type_name', '').strip()
            description = request.POST.get('description', '').strip()
            status = request.POST.get('status', 'Active')

            if not name:
                messages.error(request, 'Visitor Type Name is required.')

            elif status not in ['Active', 'Inactive']:
                messages.error(request, 'Invalid status selected.')

            elif VisitorType.objects.filter(
                visitor_type_name__iexact=name
            ).exists():

                messages.error(request, 'Visitor Type already exists.')

            else:
                VisitorType.objects.create(
                    visitor_type_name=name,
                    description=description,
                    status=status
                )

                messages.success(request, 'Visitor Type added successfully!')

        # EDIT VISITOR TYPE
        elif action == 'edit':

            visitor_id = request.POST.get('visitor_type_id')
            name = request.POST.get('visitor_type_name', '').strip()
            description = request.POST.get('description', '').strip()
            status = request.POST.get('status', 'Active')

            visitor = get_object_or_404(VisitorType, id=visitor_id)

            if not name:
                messages.error(request, 'Visitor Type Name is required.')

            elif status not in ['Active', 'Inactive']:
                messages.error(request, 'Invalid status selected.')

            elif VisitorType.objects.filter(
                visitor_type_name__iexact=name
            ).exclude(id=visitor.id).exists():

                messages.error(request, 'This Visitor Type already exists.')

            else:
                visitor.visitor_type_name = name
                visitor.description = description
                visitor.status = status
                visitor.save()

                messages.success(request, 'Visitor Type updated successfully!')

        # DELETE VISITOR TYPE
        elif action == 'delete':

            visitor_id = request.POST.get('visitor_type_id')

            visitor = get_object_or_404(VisitorType, id=visitor_id)

            visitor.delete()

            messages.success(request, 'Visitor Type deleted successfully!')

        else:
            messages.error(request, 'Invalid action.')

        return redirect('visitor_types_page')

    # DISPLAY VISITOR TYPES
    visitor_types = VisitorType.objects.all().order_by('-id')

    context = {
        'visitor_types': visitor_types,
        'total_types': visitor_types.count(),
        'active_types': visitor_types.filter(status='Active').count(),
        'inactive_types': visitor_types.filter(status='Inactive').count(),
    }

    return render(request, 'visitor_types.html', context)



def department_view(request):

    if request.method == 'POST':

        action = request.POST.get('action')

        # ADD DEPARTMENT
        if action == 'add':

            name = request.POST.get('department_name', '').strip()
            description = request.POST.get('description', '').strip()
            status = request.POST.get('status', 'Active')

            if not name:
                messages.error(request, 'Department Name is required.')

            elif status not in ['Active', 'Inactive']:
                messages.error(request, 'Invalid status selected.')

            elif Department.objects.filter(
                department_name__iexact=name
            ).exists():
                messages.error(request, 'Department already exists.')

            else:
                Department.objects.create(
                    department_name=name,
                    description=description,
                    status=status
                )

                messages.success(
                    request,
                    'Department added successfully!'
                )

        # EDIT DEPARTMENT
        elif action == 'edit':

            department_id = request.POST.get('department_id')
            department = get_object_or_404(
                Department,
                id=department_id
            )

            name = request.POST.get('department_name', '').strip()
            description = request.POST.get('description', '').strip()
            status = request.POST.get('status', 'Active')

            if not name:
                messages.error(request, 'Department Name is required.')

            elif status not in ['Active', 'Inactive']:
                messages.error(request, 'Invalid status selected.')

            elif Department.objects.filter(
                department_name__iexact=name
            ).exclude(id=department.id).exists():
                messages.error(request, 'Department already exists.')

            else:
                department.department_name = name
                department.description = description
                department.status = status
                department.save()

                messages.success(
                    request,
                    'Department updated successfully!'
                )

        # DELETE DEPARTMENT
        elif action == 'delete':

            department_id = request.POST.get('department_id')

            department = get_object_or_404(
                Department,
                id=department_id
            )

            # Check assigned designations
            if Designation.objects.filter(
                department=department
            ).exists():

                messages.error(
                    request,
                    f"Cannot delete '{department.department_name}'. "
                    "This department has designations assigned."
                )

            # Check assigned employees
            elif Employee.objects.filter(
                department=department
            ).exists():

                messages.error(
                    request,
                    f"Cannot delete '{department.department_name}'. "
                    "This department is assigned to employees."
                )

            else:
                department.delete()

                messages.success(
                    request,
                    'Department deleted successfully!'
                )

        else:
            messages.error(request, 'Invalid action.')

        return redirect('departments_page')

    # DISPLAY DEPARTMENTS
    departments = Department.objects.all()

    context = {
        'departments': departments,
        'total_departments': departments.count(),
        'active_departments': departments.filter(
            status='Active'
        ).count(),
        'inactive_departments': departments.filter(
            status='Inactive'
        ).count(),
    }

    return render(request, 'departments.html', context)




def designation_view(request):

    if request.method == 'POST':

        action = request.POST.get('action')

        # ADD DESIGNATION
        if action == 'add':

            name = request.POST.get('designation_name', '').strip()
            department_id = request.POST.get('department')
            description = request.POST.get('description', '').strip()
            status = request.POST.get('status', 'Active')

            department = get_object_or_404(
                Department, id=department_id
            ) if department_id else None

            if not name:
                messages.error(request, 'Designation Name is required.')

            elif not department:
                messages.error(request, 'Please select a department.')

            elif status not in ['Active', 'Inactive']:
                messages.error(request, 'Invalid status selected.')

            elif Designation.objects.filter(
                designation_name__iexact=name,
                department=department
            ).exists():
                messages.error(
                    request,
                    'This designation already exists in this department.'
                )

            else:
                Designation.objects.create(
                    designation_name=name,
                    department=department,
                    description=description,
                    status=status
                )

                messages.success(
                    request,
                    'Designation added successfully!'
                )

        # EDIT DESIGNATION
        elif action == 'edit':

            designation_id = request.POST.get('designation_id')
            designation = get_object_or_404(
                Designation, id=designation_id
            )

            name = request.POST.get('designation_name', '').strip()
            department_id = request.POST.get('department')
            description = request.POST.get('description', '').strip()
            status = request.POST.get('status', 'Active')

            department = get_object_or_404(
                Department, id=department_id
            ) if department_id else None

            if not name:
                messages.error(request, 'Designation Name is required.')

            elif not department:
                messages.error(request, 'Please select a department.')

            elif status not in ['Active', 'Inactive']:
                messages.error(request, 'Invalid status selected.')

            elif Designation.objects.filter(
                designation_name__iexact=name,
                department=department
            ).exclude(id=designation.id).exists():
                messages.error(
                    request,
                    'This designation already exists in this department.'
                )

            else:
                designation.designation_name = name
                designation.department = department
                designation.description = description
                designation.status = status
                designation.save()

                messages.success(
                    request,
                    'Designation updated successfully!'
                )

        # DELETE DESIGNATION
        elif action == 'delete':

            designation_id = request.POST.get('designation_id')
            designation = get_object_or_404(
                Designation, id=designation_id
            )

            # CHECK EMPLOYEE ASSIGNMENT
            if Employee.objects.filter(
                designation=designation
            ).exists():

                messages.error(
                    request,
                    f"Cannot delete '{designation.designation_name}'. "
                    "This designation is assigned to an employee."
                )

            else:
                designation.delete()

                messages.success(
                    request,
                    'Designation deleted successfully!'
                )

        else:
            messages.error(request, 'Invalid action.')

        return redirect('designations_page')

    # DISPLAY DESIGNATIONS
    designations = Designation.objects.select_related(
        'department'
    ).all()

    departments = Department.objects.filter(status='Active')

    context = {
        'designations': designations,
        'departments': departments,
        'total_designations': designations.count(),
        'active_designations': designations.filter(
            status='Active'
        ).count(),
        'inactive_designations': designations.filter(
            status='Inactive'
        ).count(),
    }

    return render(request, 'designations.html', context)

def export_visitors(request, file_format):

    visitors = Visitor.objects.select_related(
        'visitor_type', 'employee'
    ).all().order_by('-created_at')

    # Common data for all formats
    headers = [
        'Visitor ID',
        'Visitor Name',
        'Mobile',
        'Email',
        'Visitor Type',
        'Address',
        'To Visit',
        'Purpose',
        'Visit Date',
        'Entry Time',
        'Expected Exit Time',
        'Exit Time',
        'Vehicle Number',
        'Status'
    ]

    rows = []

    for visitor in visitors:

        rows.append([
            visitor.visitor_id,
            visitor.visitor_name,
            visitor.mobile,
            visitor.email or '--',
            visitor.visitor_type.visitor_type_name,
            visitor.address or '--',
            visitor.employee.employee_name,
            visitor.purpose,
            visitor.visit_date.strftime('%d-%m-%Y'),
            visitor.entry_time.strftime('%I:%M %p') if visitor.entry_time else '--',
            visitor.expected_exit_time.strftime('%I:%M %p') if visitor.expected_exit_time else '--',
            visitor.exit_time.strftime('%I:%M %p') if visitor.exit_time else '--',
            visitor.vehicle_number or '--',
            visitor.status
        ])

    

    # CSV Export
    if file_format == 'csv':

        response = HttpResponse(
            content_type='text/csv'
        )

        response['Content-Disposition'] = (
            'attachment; filename="visitor_report.csv"'
        )

        response.write('\ufeff')

        writer = csv.writer(response)

        writer.writerow(headers)
        writer.writerows(rows)

        return response

    # Excel Export
    elif file_format == 'excel':

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = 'Visitor Report'

        sheet.append(headers)

        for row in rows:
            sheet.append(row)

        # Column widths
        widths = [
    18, 25, 16, 28, 20, 30, 25,
    20, 18, 18, 22, 18, 20, 16
    ]

        for index, width in enumerate(widths, start=1):
            sheet.column_dimensions[
                chr(64 + index)
            ].width = width

        # Header styling
        for cell in sheet[1]:
            cell.font = cell.font.copy(bold=True, color='FFFFFF')
            cell.fill = __import__(
                'openpyxl'
            ).styles.PatternFill(
                start_color='2563EB',
                end_color='2563EB',
                fill_type='solid'
            )

        output = BytesIO()
        workbook.save(output)
        output.seek(0)

        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )

        response['Content-Disposition'] = (
            'attachment; filename="visitor_report.xlsx"'
        )

        return response

    # PDF Export
        # ================= PDF EXPORT =================

    elif file_format == 'pdf':

        output = BytesIO()

        document = SimpleDocTemplate(
            output,
            pagesize=landscape(A3),
            rightMargin=15 * mm,
            leftMargin=15 * mm,
            topMargin=15 * mm,
            bottomMargin=15 * mm
        )

        # Header style
        header_style = ParagraphStyle(
            'HeaderStyle',
            fontName='Helvetica-Bold',
            fontSize=7,
            leading=9,
            textColor=colors.white,
            alignment=TA_CENTER
        )

        # Body style
        body_style = ParagraphStyle(
            'BodyStyle',
            fontName='Helvetica',
            fontSize=7,
            leading=9,
            textColor=colors.black,
            alignment=TA_LEFT,
            wordWrap='CJK'
        )

        # Convert data into wrapped paragraphs
        pdf_data = []

        # Header row
        pdf_data.append([
            Paragraph(escape(str(col)), header_style)
            for col in headers
        ])

        # Data rows
        for row in rows:
            pdf_data.append([
                Paragraph(escape(str(value)), body_style)
                for value in row
            ])

        # Column widths - total 1110 points
        column_widths = [
            70,   # Visitor ID
            90,   # Visitor Name
            65,   # Mobile
            115,  # Email
            85,   # Visitor Type
            100,  # Address
            90,   # To Visit
            75,   # Purpose
            70,   # Visit Date
            65,   # Entry Time
            80,   # Expected Exit
            65,   # Exit Time
            80,   # Vehicle Number
            60    # Status
        ]

        table = LongTable(
            pdf_data,
            colWidths=column_widths,
            repeatRows=1,
            hAlign='CENTER'
        )

        table.setStyle(TableStyle([

            # Header
            ('BACKGROUND', (0, 0), (-1, 0),
             colors.HexColor('#2563EB')),

            ('TEXTCOLOR', (0, 0), (-1, 0),
             colors.white),

            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),

            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),

            # Grid
            ('GRID', (0, 0), (-1, -1),
             0.5, colors.HexColor('#CBD5E1')),

            # Padding
            ('LEFTPADDING', (0, 0), (-1, -1), 5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 5),
            ('TOPPADDING', (0, 0), (-1, -1), 7),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 7),

            # Alternate row colors
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [
                colors.white,
                colors.HexColor('#F1F5F9')
            ]),

        ]))

        # PDF title
        title_style = ParagraphStyle(
            'TitleStyle',
            fontName='Helvetica-Bold',
            fontSize=16,
            leading=20,
            alignment=TA_CENTER,
            textColor=colors.HexColor('#1E293B')
        )

        story = [
            Paragraph('VISITOR MANAGEMENT REPORT', title_style),
            Spacer(1, 10 * mm),
            table
        ]

        document.build(story)

        response = HttpResponse(
            output.getvalue(),
            content_type='application/pdf'
        )

        response['Content-Disposition'] = (
            'attachment; filename="visitor_report.pdf"'
        )

        return response

    else:
        return HttpResponse('Invalid export format', status=400)


from datetime import date, datetime, timedelta


@admin_required
def report_view(request):

    today = timezone.localdate()

    # --------------------------------
    # BASE VISITOR QUERYSET
    # --------------------------------

    visitors = Visitor.objects.select_related(
        'visitor_type',
        'employee',
        'employee__department'
    ).all()

    # --------------------------------
    # FILTER VALUES
    # --------------------------------

    from_date = request.GET.get('from_date', '')
    to_date = request.GET.get('to_date', '')
    visitor_type_id = request.GET.get('visitor_type', '')
    department_id = request.GET.get('department', '')
    status = request.GET.get('status', '')

    # Date validation
    try:
        if from_date:
            date.fromisoformat(from_date)
            visitors = visitors.filter(visit_date__gte=from_date)
    except ValueError:
        from_date = ''

    try:
        if to_date:
            date.fromisoformat(to_date)
            visitors = visitors.filter(visit_date__lte=to_date)
    except ValueError:
        to_date = ''

    # Visitor Type filter
    if visitor_type_id:
        visitors = visitors.filter(
            visitor_type_id=visitor_type_id
        )

    # Department filter
    if department_id:
        visitors = visitors.filter(
            employee__department_id=department_id
        )

    # Status filter
    if status in ['Inside', 'Checked Out']:
        visitors = visitors.filter(status=status)
    else:
        status = ''

    visitors = visitors.order_by(
        '-visit_date',
        '-entry_time'
    )

    # --------------------------------
    # STATISTICS
    # --------------------------------

    total_visitors = visitors.count()

    checked_in = total_visitors

    checked_out = visitors.filter(
        status='Checked Out'
    ).count()

    currently_inside = visitors.filter(
        status='Inside'
    ).count()

    # Average visit duration for checked-out visitors
    durations = []

    completed_visitors = visitors.filter(
        status='Checked Out',
        exit_time__isnull=False
    )

    for visitor in completed_visitors:

        if visitor.entry_time and visitor.exit_time:

            entry = datetime.combine(
                visitor.visit_date,
                visitor.entry_time
            )

            exit_time = datetime.combine(
                visitor.visit_date,
                visitor.exit_time
            )

            # Handle visits crossing midnight
            if exit_time < entry:
                exit_time += timedelta(days=1)

            durations.append(
                (exit_time - entry).total_seconds()
            )

    if durations:
        average_seconds = sum(durations) / len(durations)
        average_minutes = int(average_seconds // 60)

        average_duration = (
            f"{average_minutes // 60:02d}h "
            f"{average_minutes % 60:02d}m"
        )
    else:
        average_duration = "00h 00m"

    # --------------------------------
    # VISITOR TREND CHART
    # --------------------------------

    try:
        days = int(request.GET.get('days', 7))
    except (ValueError, TypeError):
        days = 7

    if days not in [7, 30]:
        days = 7

    trend_start = today - timedelta(days=days - 1)

    trend_data = visitors.filter(
        visit_date__range=[trend_start, today]
    ).values('visit_date').annotate(
        total=Count('id')
    ).order_by('visit_date')

    trend_map = {
        item['visit_date']: item['total']
        for item in trend_data
    }

    trend_labels = []
    trend_counts = []

    for i in range(days):
        current_date = trend_start + timedelta(days=i)

        trend_labels.append(
            current_date.strftime('%d %b')
        )

        trend_counts.append(
            trend_map.get(current_date, 0)
        )

    # --------------------------------
    # VISITOR TYPE CHART
    # --------------------------------

    visitor_type_data = visitors.values(
        'visitor_type__visitor_type_name'
    ).annotate(
        total=Count('id')
    ).order_by('-total')

    visitor_type_labels = [
        item['visitor_type__visitor_type_name'] or 'Unknown'
        for item in visitor_type_data
    ]

    visitor_type_counts = [
        item['total']
        for item in visitor_type_data
    ]

    # --------------------------------
    # DEPARTMENT CHART
    # --------------------------------

    department_data = visitors.values(
        'employee__department__department_name'
    ).annotate(
        total=Count('id')
    ).order_by('-total')

    department_labels = [
        item['employee__department__department_name'] or 'Unassigned'
        for item in department_data
    ]

    department_counts = [
        item['total']
        for item in department_data
    ]

    # --------------------------------
    # GATEKEEPER ASSIGNMENT SUMMARY
    # --------------------------------

    gatekeeper_data = Gatekeeper.objects.values(
        'assigned_gate'
    ).annotate(
        total=Count('id')
    ).order_by('-total')

    # --------------------------------
    # FILTER DROPDOWNS
    # --------------------------------

    visitor_types = VisitorType.objects.filter(
        status='Active'
    ).order_by('visitor_type_name')

    departments = Department.objects.filter(
        status='Active'
    ).order_by('department_name')

    # --------------------------------
    # CONTEXT
    # --------------------------------

    context = {
        'visitors': visitors,

        'total_visitors': total_visitors,
        'checked_in': checked_in,
        'checked_out': checked_out,
        'currently_inside': currently_inside,
        'average_duration': average_duration,

        'trend_labels': json.dumps(trend_labels),
        'trend_counts': json.dumps(trend_counts),

        'visitor_type_labels': json.dumps(visitor_type_labels),
        'visitor_type_counts': json.dumps(visitor_type_counts),

        'department_labels': json.dumps(department_labels),
        'department_counts': json.dumps(department_counts),

        'gatekeeper_data': gatekeeper_data,

        'visitor_types': visitor_types,
        'departments': departments,

        'from_date': from_date,
        'to_date': to_date,
        'selected_visitor_type': visitor_type_id,
        'selected_department': department_id,
        'selected_status': status,
        'selected_days': days,
    }

    return render(request, 'reports.html', context)


@module_permission_required('settings')
def setting_view(request):

    settings, created = SystemSettings.objects.get_or_create(pk=1)

    if request.method == "POST":

        # Company Profile
        settings.company_name = request.POST.get("company_name", "").strip()
        settings.company_email = request.POST.get("company_email", "").strip()
        settings.contact_number = request.POST.get("contact_number", "").strip()
        settings.website = request.POST.get("website", "").strip()
        settings.company_address = request.POST.get("company_address", "").strip()

        # General Settings
        settings.timezone = request.POST.get("timezone", "Asia/Kolkata")
        settings.date_format = request.POST.get("date_format", "DD-MM-YYYY")
        settings.default_visitor_status = request.POST.get(
            "default_visitor_status", "Inside"
        )
        settings.visitor_id_prefix = request.POST.get(
            "visitor_id_prefix", "VIS-"
        ).strip()

        # Notification Settings
        settings.notify_new_visitor = request.POST.get("notify_new_visitor") == "on"
        settings.notify_checkin = request.POST.get("notify_checkin") == "on"
        settings.notify_checkout = request.POST.get("notify_checkout") == "on"

        # Security Preferences
        settings.two_factor_auth = request.POST.get("two_factor_auth") == "on"
        settings.auto_logout = request.POST.get("auto_logout") == "on"

        settings.save()

        messages.success(request, "Settings saved successfully!")

        return redirect("setting_page")

    return render(request, "settings.html", {
        "settings": settings
    })


def gatekeeper_permissions_view(request):

    gatekeepers = Gatekeeper.objects.all().order_by('name')

    allowed_modules = [
        'dashboard',
        'departments',
        'designations',
        'employees',
        'visitor_types',
        'add_visitor',
        'visitor_list',
        'create_pass',
        'reports',
        'settings',
    ]

    

    selected_gatekeeper = None
    selected_permissions = []
    

    if request.method == 'POST':

        gatekeeper_id = request.POST.get('gatekeeper_id')

        if not gatekeeper_id:
            messages.error(request, 'Please select a Gatekeeper first.')
            return redirect('gatekeeper_permissions')

        selected_gatekeeper = get_object_or_404(
            Gatekeeper,
            id=gatekeeper_id
        )

        selected_permissions = [
            item for item in request.POST.getlist('sidebar_permissions')
            if item in allowed_modules
        ]

        

        GatekeeperPermission.objects.update_or_create(
            gatekeeper_id=selected_gatekeeper.id,
            defaults={
                'sidebar_permissions': selected_permissions,
                
            }
        )

        messages.success(
            request,
            f'Permissions saved for {selected_gatekeeper.name}!'
        )

        return redirect(
            f'{request.path}?gatekeeper={selected_gatekeeper.id}'
        )
    gatekeeper_id = request.GET.get('gatekeeper')

    if gatekeeper_id:
        selected_gatekeeper = get_object_or_404(
            Gatekeeper,
            id=gatekeeper_id
        )

        permission = GatekeeperPermission.objects.filter(
            gatekeeper=selected_gatekeeper
        ).first()

        if permission:
            selected_permissions = permission.sidebar_permissions
           

    context = {
        'gatekeepers': gatekeepers,
        'selected_gatekeeper': selected_gatekeeper,
        'selected_permissions': selected_permissions,
        
    }

    return render(
        request,
        'gatekeeper_permissions.html',
        context
    )

def export_gatekeepers(request, file_format):

    gatekeepers = Gatekeeper.objects.all().order_by('name')

    headers = [
        'Gatekeeper ID',
        'Gatekeeper Name',
        'Mobile',
        'Email',
        'Gender',
        'Assigned Gate',
        'Shift',
        'Joining Date',
        'Status',
        'Address'
    ]

    rows = []

    for gatekeeper in gatekeepers:

        rows.append([
            gatekeeper.employee_id,
            gatekeeper.name,
            gatekeeper.mobile,
            gatekeeper.email or '--',
            gatekeeper.gender,
            gatekeeper.assigned_gate,
            gatekeeper.shift,
            gatekeeper.joining_date.strftime('%d-%m-%Y'),
            gatekeeper.status,
            gatekeeper.address or '--'
        ])

    # ================= CSV EXPORT =================

    if file_format == 'csv':

        response = HttpResponse(
            content_type='text/csv; charset=utf-8'
        )

        response['Content-Disposition'] = (
            'attachment; filename="gatekeeper_report.csv"'
        )

        response.write('\ufeff')

        writer = csv.writer(response)
        writer.writerow(headers)
        writer.writerows(rows)

        return response

    # ================= EXCEL EXPORT =================

    elif file_format == 'excel':

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = 'Gatekeeper Report'

        sheet.append(headers)

        for row in rows:
            sheet.append(row)

        # Header styling
        for cell in sheet[1]:
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill(
                start_color='2563EB',
                end_color='2563EB',
                fill_type='solid'
            )
            cell.alignment = Alignment(horizontal='center')

        # Column widths
        widths = [18, 25, 16, 28, 12, 18, 15, 18, 15, 30]

        for index, width in enumerate(widths, start=1):
            sheet.column_dimensions[
                sheet.cell(row=1, column=index).column_letter
            ].width = width

        output = BytesIO()
        workbook.save(output)
        output.seek(0)

        response = HttpResponse(
            output.getvalue(),
            content_type=(
                'application/vnd.openxmlformats-officedocument.'
                'spreadsheetml.sheet'
            )
        )

        response['Content-Disposition'] = (
            'attachment; filename="gatekeeper_report.xlsx"'
        )

        return response

    # ================= PDF EXPORT =================

    elif file_format == 'pdf':

        output = BytesIO()

        document = SimpleDocTemplate(
            output,
            pagesize=landscape(A4),
            rightMargin=20,
            leftMargin=20,
            topMargin=30,
            bottomMargin=30
        )

        data = [headers] + rows

        table = Table(
            data,
            repeatRows=1,
            colWidths=[
                65, 85, 65, 100, 45,
                65, 55, 65, 50, 100
            ]
        )

        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0),
             colors.HexColor('#2563EB')),

            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),

            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),

            ('FONTSIZE', (0, 0), (-1, -1), 7),

            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),

            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),

            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),

            ('PADDING', (0, 0), (-1, -1), 5),

            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [
                colors.white,
                colors.HexColor('#F1F5F9')
            ]),
        ]))

        document.build([table])

        response = HttpResponse(
            output.getvalue(),
            content_type='application/pdf'
        )

        response['Content-Disposition'] = (
            'attachment; filename="gatekeeper_report.pdf"'
        )

        return response

    return HttpResponse('Invalid export format', status=400)


from django.views.decorators.http import require_POST
from .models import AdminProfile, AdminNotification


@admin_required
def admin_profile_view(request):

    profile, created = AdminProfile.objects.get_or_create(pk=1)

    if request.method == "POST":

        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip()
        mobile = request.POST.get("mobile", "").strip()

        if not name or not email:
            messages.error(request, "Name and email are required.")
            return redirect("admin_profile")

        profile.name = name
        profile.email = email
        profile.mobile = mobile

        
        # Upload new photo
        if request.FILES.get("photo"):
            profile.photo = request.FILES["photo"]

        # Remove existing photo
        elif request.POST.get("remove_photo") == "1":
            if profile.photo:
                profile.photo.delete(save=False)

            profile.photo = None

        profile.save()


        messages.success(request, "Admin profile updated successfully.")
        return redirect("admin_profile")

    return render(request, "admin_profile.html", {
        "profile": profile
    })


@admin_required
@require_POST
def mark_all_notifications_read(request):

    AdminNotification.objects.filter(
        is_read=False
    ).update(is_read=True)

    messages.success(request, "All notifications marked as read.")

    return redirect(
        request.POST.get("next")
        if request.POST.get("next", "").startswith("/")
        and not request.POST.get("next", "").startswith("//")
        else "dashboard_page"
    )






@login_required(login_url='login_page')
def support_view(request):

    # Admin and active Gatekeeper can access support
    is_admin = request.session.get('superadmin_logged_in', False)

    if not is_admin:
        try:
            gatekeeper = request.user.gatekeeper_profile

            if gatekeeper.status != 'Active':
                logout(request)
                messages.error(request, "Your account is inactive.")
                return redirect('login_page')

        except Gatekeeper.DoesNotExist:
            return redirect('login_page')

    profile = AdminProfile.objects.filter(pk=1).first()

    if request.method == "POST":

        email = request.POST.get('email', '').strip()
        subject = request.POST.get('subject', '').strip()
        message = request.POST.get('message', '').strip()

        if not email or not subject or not message:
            messages.error(request, "Please fill all fields.")

        else:
            SupportTicket.objects.create(
                email=email,
                subject=subject,
                message=message
            )

            messages.success(
                request,
                "Your support request has been submitted successfully!"
            )

            return redirect('support_page')

    context = {
        'profile': profile
    }

    return render(request, 'support.html', context)


# =====================================
# FORGOT PASSWORD
# =====================================

def forgot_password_view(request):

    if request.method == 'POST':

        email = request.POST.get('email', '').strip()

        if not email:
            return render(request, 'forgot_password.html', {
                'error': 'Please enter your email address.'
            })

        user = User.objects.filter(email__iexact=email).first()

        # Generic response prevents revealing whether an email exists
        if user and user.is_active:

            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)

            reset_path = reverse(
                'reset_password',
                kwargs={
                    'uidb64': uid,
                    'token': token
                }
            )

            reset_link = request.build_absolute_uri(reset_path)

            subject = 'VisitorDesk - Password Reset'

            message = f"""
Hello,

We received a request to reset your VisitorDesk password.

Click the link below to set a new password:

{reset_link}

If you did not request this, ignore this email.

Regards,
VisitorDesk Team
"""

            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=False
            )

        return render(request, 'password_reset_message.html', {
            'message': 'If an account exists with that email, a password reset link has been sent.'
        })

    return render(request, 'forgot_password.html')


# =====================================
# RESET PASSWORD
# =====================================

def reset_password_view(request, uidb64, token):

    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)

    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is None or not default_token_generator.check_token(user, token):

        return render(request, 'password_reset_message.html', {
            'message': 'This password reset link is invalid or expired.'
        })

    if request.method == 'POST':

        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not password or not confirm_password:
            return render(request, 'reset_password.html', {
                'error': 'Please fill both password fields.'
            })

        elif password != confirm_password:
            return render(request, 'reset_password.html', {
                'error': 'Passwords do not match.'
            })

        elif len(password) < 8:
            return render(request, 'reset_password.html', {
                'error': 'Password must be at least 8 characters.'
            })

        user.set_password(password)
        user.save()

        return render(request, 'password_reset_message.html', {
            'message': 'Your password has been changed successfully. You can now login.'
        })

    return render(request, 'reset_password.html')


@module_permission_required('create_pass')
def create_pass_view(request):

    generated_pass = None
    edit_pass = None
    settings_obj = SystemSettings.objects.filter(pk=1).first()

    if request.method == 'POST':
        pass_id = request.POST.get('pass_id')
        full_name = request.POST.get('full_name', '').strip()
        mobile = request.POST.get('mobile', '').strip()
        email = request.POST.get('email', '').strip()
        pass_type = request.POST.get('pass_type', 'Internship')
        organization = request.POST.get('organization', '').strip()
        department_id = request.POST.get('department') or None
        mentor_id = request.POST.get('mentor_or_host') or None
        valid_from_str = request.POST.get('valid_from', '').strip()
        valid_to_str = request.POST.get('valid_to', '').strip()
        purpose = request.POST.get('purpose', '').strip()
        photo = request.FILES.get('photo')

        if pass_id:
            edit_pass = VisitorPass.objects.filter(id=pass_id).first()

        try:
            valid_from_date = date.fromisoformat(valid_from_str) if valid_from_str else None
            valid_to_date = date.fromisoformat(valid_to_str) if valid_to_str else None
        except ValueError:
            valid_from_date = None
            valid_to_date = None

        if not full_name or not mobile or not valid_from_date or not valid_to_date:
            messages.error(request, 'Please fill all required fields with valid dates.')
        elif valid_to_date < valid_from_date:
            messages.error(request, 'Valid To date cannot be earlier than Valid From date.')
        else:
            # EDIT / RENEW EXISTING PASS
            if pass_id:
                vpass = get_object_or_404(VisitorPass, id=pass_id)
                vpass.full_name = full_name
                vpass.mobile = mobile
                vpass.email = email or None
                vpass.pass_type = pass_type
                vpass.organization = organization or None
                vpass.department_id = department_id
                vpass.mentor_or_host_id = mentor_id
                vpass.valid_from = valid_from_date
                vpass.valid_until = valid_to_date
                vpass.purpose = purpose or None
                if photo:
                    vpass.photo = photo
                vpass.save()

                generated_pass = vpass
                edit_pass = None
                messages.success(
                    request,
                    f'Pass {vpass.pass_number} updated / renewed successfully!'
                )
            # CREATE NEW PASS
            else:
                generated_pass = VisitorPass.objects.create(
                    full_name=full_name,
                    mobile=mobile,
                    email=email or None,
                    pass_type=pass_type,
                    organization=organization or None,
                    department_id=department_id,
                    mentor_or_host_id=mentor_id,
                    valid_from=valid_from_date,
                    valid_until=valid_to_date,
                    purpose=purpose or None,
                    photo=photo
                )
                messages.success(
                    request,
                    f'Pass {generated_pass.pass_number} created successfully!'
                )

    # GET Request: Edit/Renew mode ya Preview mode check karein
    edit_id = request.GET.get('edit_id')
    if not edit_pass and edit_id:
        edit_pass = VisitorPass.objects.select_related(
            'department', 'mentor_or_host'
        ).filter(id=edit_id).first()
        if edit_pass and not generated_pass:
            generated_pass = edit_pass

    preview_id = request.GET.get('pass_id')
    if not generated_pass and preview_id:
        generated_pass = VisitorPass.objects.select_related(
            'department', 'mentor_or_host'
        ).filter(id=preview_id).first()

    recent_passes = VisitorPass.objects.select_related(
        'department', 'mentor_or_host'
    ).all()

    context = {
        'generated_pass': generated_pass,
        'edit_pass': edit_pass,
        'recent_passes': recent_passes,
        'departments': Department.objects.filter(status='Active'),
        'employees': Employee.objects.filter(status='Active'),
        'visitor_types': VisitorType.objects.filter(status='Active'),
        'pass_types': VisitorPass.PASS_TYPE_CHOICES,
        'company_name': settings_obj.company_name if settings_obj and settings_obj.company_name else 'VisitorDesk',
        'today': timezone.localdate().isoformat(),
    }

    return render(request, 'create_pass.html', context)

@login_required(login_url='login_page')
def hod_employee_list(request):

    try:
        hod = request.user.department_head_profile
    except DepartmentHead.DoesNotExist:
        return redirect('login_page')

    if hod.status != 'Active':
        logout(request)
        messages.error(request, 'Your HOD account is inactive.')
        return redirect('login_page')

    # Sirf usi HOD ke department ke employees
    employees = Employee.objects.filter(
        department=hod.department
    ).select_related('designation').order_by('employee_name')

    context = {
        'hod': hod,
        'employees': employees,
        'total_employees': employees.count(),
        'active_employees': employees.filter(status='Active').count(),
        'inactive_employees': employees.filter(status='Inactive').count(),
    }

    return render(request, 'hod_employee_list.html', context)

import os
from reportlab.platypus import Image as RLImage


@module_permission_required('create_pass')
def download_pass_pdf(request, pass_id):

    vpass = get_object_or_404(
        VisitorPass.objects.select_related('department', 'mentor_or_host'),
        id=pass_id
    )
    settings_obj = SystemSettings.objects.filter(pk=1).first()
    company_name = (
        settings_obj.company_name
        if settings_obj and settings_obj.company_name
        else 'VisitorDesk'
    )

    buffer = BytesIO()
    # Portrait ID Badge Size (105mm x 148mm - A6)
    doc = SimpleDocTemplate(
        buffer,
        pagesize=(105 * mm, 148 * mm),
        rightMargin=7 * mm,
        leftMargin=7 * mm,
        topMargin=6 * mm,
        bottomMargin=6 * mm
    )

    styles = getSampleStyleSheet()

    header_style = ParagraphStyle(
        'PassHeader',
        parent=styles['Title'],
        fontSize=12,
        textColor=colors.white,
        alignment=TA_CENTER,
        spaceAfter=1
    )
    sub_style = ParagraphStyle(
        'PassSub',
        parent=styles['Normal'],
        fontSize=7.5,
        textColor=colors.HexColor('#DBEAFE'),
        alignment=TA_CENTER
    )
    label_style = ParagraphStyle(
        'PassLabel',
        parent=styles['Normal'],
        fontSize=7.5,
        textColor=colors.HexColor('#64748B')
    )
    val_style = ParagraphStyle(
        'PassVal',
        parent=styles['Normal'],
        fontSize=8.5,
        fontName='Helvetica-Bold',
        textColor=colors.HexColor('#0F172A')
    )
    photo_box_text = ParagraphStyle(
        'PhotoBoxText',
        parent=styles['Normal'],
        fontSize=7,
        leading=9,
        textColor=colors.HexColor('#64748B'),
        alignment=TA_CENTER
    )

    # Top Banner Table
    banner = Table(
        [[Paragraph(escape(company_name), header_style)],
         [Paragraph(f"{escape(vpass.pass_type.upper())} PASS • {escape(vpass.pass_number)}", sub_style)]],
        colWidths=[91 * mm]
    )
    banner.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#1D4ED8')),
        ('TOPPADDING', (0, 0), (-1, 0), 6),
        ('BOTTOMPADDING', (0, 1), (-1, 1), 6),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
    ]))

    # Photo Ya Empty Rectangle Box (24mm x 28mm)
    photo_cell = None
    if vpass.photo and getattr(vpass.photo, 'path', None) and os.path.exists(vpass.photo.path):
        try:
            photo_cell = RLImage(vpass.photo.path, width=22 * mm, height=26 * mm)
        except Exception:
            photo_cell = None

    if photo_cell is None:
        photo_cell = Paragraph('AFFIX<br/>PHOTO<br/>HERE', photo_box_text)

    photo_box = Table([[photo_cell]], colWidths=[24 * mm], rowHeights=[28 * mm])
    photo_box.setStyle(TableStyle([
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#64748B')),
        ('LINEABOVE', (0, 0), (-1, -1), 1, colors.HexColor('#64748B')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8FAFC')),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 2),
        ('RIGHTPADDING', (0, 0), (-1, -1), 2),
        ('TOPPADDING', (0, 0), (-1, -1), 2),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ]))

    # Details Table
    details = [
        [Paragraph('Full Name', label_style), Paragraph(escape(vpass.full_name), val_style)],
        [Paragraph('Mobile', label_style), Paragraph(escape(vpass.mobile), val_style)],
        [Paragraph('College / Org', label_style), Paragraph(escape(vpass.organization or '--'), val_style)],
        [Paragraph('Department', label_style), Paragraph(escape(vpass.department.department_name if vpass.department else '--'), val_style)],
        [Paragraph('Mentor / Host', label_style), Paragraph(escape(vpass.mentor_or_host.employee_name if vpass.mentor_or_host else '--'), val_style)],
        [Paragraph('Valid From', label_style), Paragraph(vpass.valid_from.strftime('%d %b %Y'), val_style)],
        [Paragraph('Valid Until', label_style), Paragraph(vpass.valid_until.strftime('%d %b %Y'), val_style)],
    ]

    info_table = Table(details, colWidths=[29 * mm, 62 * mm])
    info_table.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#CBD5E1')),
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#F8FAFC')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
    ]))

    footer_note = ParagraphStyle(
        'FooterNote',
        parent=styles['Normal'],
        fontSize=6.8,
        textColor=colors.HexColor('#64748B'),
        alignment=TA_CENTER
    )

    elements = [
        banner,
        Spacer(1, 3.5 * mm),
        photo_box,
        Spacer(1, 3.5 * mm),
        info_table,
        Spacer(1, 4 * mm),
        Paragraph('Please wear this pass visibly inside the premises.<br/>Return to Reception / Gate upon completion.', footer_note)
    ]

    doc.build(elements)
    pdf = buffer.getvalue()
    buffer.close()

    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{vpass.pass_number}_{vpass.full_name}.pdf"'
    return response

@module_permission_required('create_pass')
def export_passes(request, file_format):

    passes = VisitorPass.objects.select_related(
        'department',
        'mentor_or_host'
    ).order_by('-created_at')

    search_query = request.GET.get('q', '').strip()
    category_filter = request.GET.get('category', '').strip()
    department_filter = request.GET.get('department', '').strip()

    if search_query:
        passes = passes.filter(
            Q(pass_number__icontains=search_query) |
            Q(full_name__icontains=search_query) |
            Q(mobile__icontains=search_query) |
            Q(organization__icontains=search_query)
        )

    if category_filter:
        passes = passes.filter(pass_type=category_filter)

    if department_filter:
        passes = passes.filter(department_id=department_filter)

    headers = [
        'Pass No.',
        'Full Name',
        'Mobile',
        'Email',
        'Category',
        'College / Org',
        'Department',
        'Mentor / Host',
        'Valid From',
        'Valid To',
        'Purpose'
    ]
    

    passes = VisitorPass.objects.select_related(
        'department',
        'mentor_or_host'
    ).order_by('-created_at')

    headers = [
        'Pass No.',
        'Full Name',
        'Mobile',
        'Email',
        'Category',
        'College / Org',
        'Department',
        'Mentor / Host',
        'Valid From',
        'Valid To',
        'Purpose'
    ]

    rows = []
    for item in passes:
        rows.append([
            item.pass_number,
            item.full_name,
            item.mobile,
            item.email or '--',
            item.pass_type,
            item.organization or '--',
            item.department.department_name if item.department else '--',
            item.mentor_or_host.employee_name if item.mentor_or_host else '--',
            item.valid_from.strftime('%d-%m-%Y'),
            item.valid_until.strftime('%d-%m-%Y'),
            item.purpose or '--'
        ])

    # ================= CSV EXPORT =================
    if file_format == 'csv':
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="visitor_passes.csv"'
        response.write('\ufeff')

        writer = csv.writer(response)
        writer.writerow(headers)
        writer.writerows(rows)
        return response

    # ================= EXCEL EXPORT =================
    elif file_format == 'excel':
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = 'Visitor Passes'

        worksheet.append(headers)
        for row in rows:
            worksheet.append(row)

        for cell in worksheet[1]:
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill(
                start_color='1677D2',
                end_color='1677D2',
                fill_type='solid'
            )
            cell.alignment = Alignment(horizontal='center')

        widths = [14, 22, 15, 26, 16, 24, 20, 22, 14, 14, 22]
        for index, width in enumerate(widths, start=1):
            worksheet.column_dimensions[
                worksheet.cell(row=1, column=index).column_letter
            ].width = width

        worksheet.freeze_panes = 'A2'
        worksheet.auto_filter.ref = worksheet.dimensions

        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename="visitor_passes.xlsx"'
        workbook.save(response)
        return response

    # ================= PDF EXPORT =================
    elif file_format == 'pdf':
        buffer = BytesIO()
        document = SimpleDocTemplate(
            buffer,
            pagesize=landscape(A4),
            rightMargin=15,
            leftMargin=15,
            topMargin=20,
            bottomMargin=20
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'PassReportTitle',
            parent=styles['Title'],
            alignment=TA_CENTER,
            textColor=colors.HexColor('#1677D2'),
            fontSize=16,
            spaceAfter=12
        )
        cell_style = ParagraphStyle(
            'PassCellStyle',
            parent=styles['BodyText'],
            fontSize=7,
            leading=9
        )

        elements = [
            Paragraph('VisitorDesk - Generated Passes Report', title_style),
            Spacer(1, 8)
        ]

        pdf_data = [headers]
        for row in rows:
            pdf_data.append([Paragraph(escape(str(val)), cell_style) for val in row])

        table = Table(
            pdf_data,
            repeatRows=1,
            colWidths=[55, 75, 60, 95, 60, 85, 70, 75, 55, 55, 80]
        )

        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1677D2')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 7),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [
                colors.white,
                colors.HexColor('#F2F6FA')
            ]),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))

        elements.append(table)
        document.build(elements)

        pdf = buffer.getvalue()
        buffer.close()

        response = HttpResponse(pdf, content_type='application/pdf')
        response['Content-Disposition'] = 'attachment; filename="visitor_passes.pdf"'
        return response

    return HttpResponse('Invalid export format', status=400)

@module_permission_required('department_heads')
def department_head_view(request):

    if request.method == 'POST':
        action = request.POST.get('action')

        # ==============================
        # ADD / ASSIGN DEPARTMENT HEAD
        # ==============================
        if action == 'add':
            department_id = request.POST.get('department')
            employee_id = request.POST.get('employee')
            username = request.POST.get('username', '').strip()
            password = request.POST.get('password', '')
            confirm_password = request.POST.get('confirm_password', '')
            status = request.POST.get('status', 'Active')

            if not department_id or not employee_id:
                messages.error(request, 'Please select both Department and Employee.')
                return redirect('department_heads_page')

            if not username or not password or not confirm_password:
                messages.error(request, 'Username and password are required for Department Head.')
                return redirect('department_heads_page')

            if password != confirm_password:
                messages.error(request, 'Passwords do not match.')
                return redirect('department_heads_page')

            if len(password) < 8:
                messages.error(request, 'Password must be at least 8 characters.')
                return redirect('department_heads_page')

            department = get_object_or_404(Department, id=department_id)
            employee = get_object_or_404(Employee, id=employee_id)

            if DepartmentHead.objects.filter(department=department).exists():
                messages.error(
                    request,
                    f"'{department.department_name}' already has a Department Head assigned."
                )
                return redirect('department_heads_page')

            if User.objects.filter(username__iexact=username).exists():
                messages.error(request, 'Username already exists.')
                return redirect('department_heads_page')

            try:
                user = User.objects.create_user(
                    username=username,
                    email=employee.email,
                    password=password
                )
                DepartmentHead.objects.create(
                    user=user,
                    department=department,
                    employee=employee,
                    status=status if status in ['Active', 'Inactive'] else 'Active'
                )
                messages.success(
                    request,
                    f"{employee.employee_name} assigned as Head of {department.department_name} with login access!"
                )
            except Exception:
                if 'user' in locals() and user.pk:
                    user.delete()
                messages.error(request, 'Unable to create Department Head login account.')

        # ==============================
        # EDIT DEPARTMENT HEAD
        # ==============================
        elif action == 'edit':
            head_id = request.POST.get('head_id')
            head_obj = get_object_or_404(DepartmentHead, id=head_id)

            department_id = request.POST.get('department')
            employee_id = request.POST.get('employee')
            username = request.POST.get('username', '').strip()
            new_password = request.POST.get('password', '')
            confirm_password = request.POST.get('confirm_password', '')
            status = request.POST.get('status', 'Active')

            if not department_id or not employee_id or not username:
                messages.error(request, 'Department, Employee, and Username are required.')
                return redirect('department_heads_page')

            department = get_object_or_404(Department, id=department_id)
            employee = get_object_or_404(Employee, id=employee_id)

            if DepartmentHead.objects.filter(department=department).exclude(id=head_obj.id).exists():
                messages.error(
                    request,
                    f"'{department.department_name}' already has another Department Head assigned."
                )
                return redirect('department_heads_page')

            existing_user_id = head_obj.user.id if head_obj.user else None
            if User.objects.filter(username__iexact=username).exclude(id=existing_user_id).exists():
                messages.error(request, 'Username already exists.')
                return redirect('department_heads_page')

            if not head_obj.user and (not new_password or not confirm_password):
                messages.error(request, 'Password is required to create login account.')
                return redirect('department_heads_page')

            if new_password or confirm_password:
                if new_password != confirm_password:
                    messages.error(request, 'Passwords do not match.')
                    return redirect('department_heads_page')
                if len(new_password) < 8:
                    messages.error(request, 'Password must be at least 8 characters.')
                    return redirect('department_heads_page')

            if head_obj.user:
                user = head_obj.user
                user.username = username
                user.email = employee.email
                if new_password:
                    user.set_password(new_password)
                user.save()
            else:
                user = User.objects.create_user(
                    username=username,
                    email=employee.email,
                    password=new_password
                )
                head_obj.user = user

            head_obj.department = department
            head_obj.employee = employee
            head_obj.status = status if status in ['Active', 'Inactive'] else 'Active'
            head_obj.save()

            messages.success(request, 'Department Head updated successfully!')

        # ==============================
        # DELETE / REMOVE DEPARTMENT HEAD
        # ==============================
        elif action == 'delete':
            head_id = request.POST.get('head_id')
            head_obj = get_object_or_404(DepartmentHead, id=head_id)
            dept_name = head_obj.department.department_name

            if head_obj.user:
                head_obj.user.delete()
            else:
                head_obj.delete()

            messages.success(request, f'Department Head removed from {dept_name}.')

        return redirect('department_heads_page')

    department_heads = DepartmentHead.objects.select_related(
        'user',
        'department',
        'employee',
        'employee__designation'
    ).all()

    assigned_dept_ids = department_heads.values_list('department_id', flat=True)
    available_departments = Department.objects.filter(status='Active').exclude(id__in=assigned_dept_ids)
    all_active_departments = Department.objects.filter(status='Active')
    employees = Employee.objects.select_related('department', 'designation').filter(status='Active')

    context = {
        'department_heads': department_heads,
        'available_departments': available_departments,
        'all_active_departments': all_active_departments,
        'employees': employees,
        'total_heads': department_heads.count(),
        'active_heads': department_heads.filter(status='Active').count(),
        'unassigned_departments': available_departments.count(),
    }

    return render(request, 'department_heads.html', context)

@login_required(login_url='login_page')
def hod_dashboard_view(request):

    try:
        hod = request.user.department_head_profile
    except DepartmentHead.DoesNotExist:
        return redirect('login_page')

    if hod.status != 'Active':
        logout(request)
        messages.error(request, 'Your HOD account is inactive.')
        return redirect('login_page')

    today = timezone.localdate()

    # Sirf HOD ke department ke visitors
    dept_visitors = Visitor.objects.filter(
        employee__department=hod.department
    ).select_related('visitor_type', 'employee').order_by('-visit_date', '-entry_time')

    # Pending approvals (sirf wahi jo abhi tak Pending hain — Admin ne approve kar diya toh yahan se bhi hatt jayega)
    pending_visitors = dept_visitors.filter(approval_status='Pending')

    # HOD Notifications
    hod_notifications = HODNotification.objects.filter(department_head=hod)[:10]
    unread_hod_notifications = HODNotification.objects.filter(
        department_head=hod,
        is_read=False
    ).count()

    # HOD ke department ke active passes / interns
    dept_passes = VisitorPass.objects.filter(
        department=hod.department
    ).select_related('mentor_or_host').order_by('-created_at')[:10]

    dept_employees = Employee.objects.filter(
        department=hod.department,
        status='Active'
    )

    context = {
        'hod': hod,
        'total_visitors': dept_visitors.count(),
        'today_visitors': dept_visitors.filter(visit_date=today).count(),
        'currently_inside': dept_visitors.filter(status='Inside', approval_status='Approved').count(),
        'pending_count': pending_visitors.count(),
        'pending_visitors': pending_visitors,
        'recent_visitors': dept_visitors[:15],
        'dept_passes': dept_passes,
        'dept_employees_count': dept_employees.count(),
        'hod_notifications': hod_notifications,
        'unread_hod_notifications': unread_hod_notifications,
    }

    return render(request, 'hod_dashboard.html', context)


@login_required(login_url='login_page')
def hod_approve_visitor(request, visitor_id):

    if request.method == 'POST':
        try:
            hod = request.user.department_head_profile
        except DepartmentHead.DoesNotExist:
            return redirect('login_page')

        visitor = Visitor.objects.filter(
            id=visitor_id,
            employee__department=hod.department
        ).first()

        if not visitor:
            messages.error(request, "Visitor record not found.")
            return redirect('hod_dashboard')

        if visitor.approval_status != 'Pending':
            messages.info(
                request,
                f"This visitor request was already {visitor.approval_status.lower()}."
            )
            return redirect('hod_dashboard')

        visitor.approval_status = 'Approved'
        visitor.approved_by = f"{hod.employee.employee_name} (HOD - {hod.department.department_name})"
        visitor.approved_at = timezone.now()

        # Approve hone ke baad status 'Pending' rahega jab tak Gatekeeper Mark In na kare
        visitor.status = 'Pending'
        visitor.save()

        AdminNotification.objects.create(
            title="Visitor Approved by HOD",
            message=(
                f"{visitor.visitor_name} was approved by HOD "
                f"{hod.employee.employee_name} ({hod.department.department_name}). Waiting for gate check-in."
            )
        )

        messages.success(
            request,
            f"{visitor.visitor_name} approved! Status is now Pending for Gatekeeper Mark In."
        )

    return redirect('hod_dashboard')

@module_permission_required('visitor_list')
def mark_in_visitor(request, visitor_id):

    if request.method == 'POST':

        visitor = get_object_or_404(Visitor, id=visitor_id)

        if visitor.approval_status == 'Approved' and visitor.status == 'Pending':
            visitor.entry_time = timezone.localtime().time().replace(
                microsecond=0
            )
            visitor.status = 'Inside'
            visitor.save(update_fields=['entry_time', 'status'])

            settings_obj = SystemSettings.objects.filter(pk=1).first()
            if settings_obj and settings_obj.notify_checkin:
                AdminNotification.objects.create(
                    title="Visitor Checked In",
                    message=f"{visitor.visitor_name} has been checked in at the gate."
                )

            messages.success(
                request,
                f'{visitor.visitor_name} marked in (Checked In) successfully!'
            )
        else:
            messages.warning(
                request,
                'Visitor cannot be marked in right now.'
            )

    return redirect('visitor_list')

@login_required(login_url='login_page')
def hod_reject_visitor(request, visitor_id):

    if request.method == 'POST':
        try:
            hod = request.user.department_head_profile
        except DepartmentHead.DoesNotExist:
            return redirect('login_page')

        visitor = Visitor.objects.filter(
            id=visitor_id,
            employee__department=hod.department
        ).first()

        if not visitor:
            messages.error(request, "Visitor record not found.")
            return redirect('hod_dashboard')

        if visitor.approval_status != 'Pending':
            messages.info(
                request,
                f"This visitor request was already {visitor.approval_status.lower()}."
            )
            return redirect('hod_dashboard')

        reason = request.POST.get('rejection_reason', '').strip()
        visitor.approval_status = 'Rejected'
        visitor.rejection_reason = reason or f"Rejected by HOD ({hod.employee.employee_name})"
        visitor.save(update_fields=['approval_status', 'rejection_reason'])

        AdminNotification.objects.create(
            title="Visitor Rejected by HOD",
            message=(
                f"{visitor.visitor_name}'s request was rejected by HOD "
                f"{hod.employee.employee_name} ({hod.department.department_name})."
            )
        )

        messages.warning(request, f"{visitor.visitor_name}'s request has been rejected.")

    return redirect('hod_dashboard')


@login_required(login_url='login_page')
@require_POST
def mark_hod_notifications_read(request):

    try:
        hod = request.user.department_head_profile
        HODNotification.objects.filter(
            department_head=hod,
            is_read=False
        ).update(is_read=True)
        messages.success(request, "All notifications marked as read.")
    except DepartmentHead.DoesNotExist:
        pass

    return redirect('hod_dashboard')