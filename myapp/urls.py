from django.urls import path
from django.contrib.auth import views as auth_views
from .views import *
urlpatterns=[
    path('',admin_dashboard_view,name='dashboard_page'),
    path('gatekeeper-dashboard/',gatekeeper_dashboard,name='gatekeeper_dashboard'),
    path('visitors/',visitor_list, name='visitor_list'),
    path('add-visitor/',add_visitor, name='add_visitor'),
    path('employee-list/',employee_view,name='employee_list'),
    path('mark-out/<int:visitor_id>/', mark_out_visitor, name='mark_out_visitor'),
    path('view-visitor/<int:visitor_id>/', view_visitor, name='view_visitor'),
    path('export-visitors/<str:file_format>/',export_visitors,name='export_visitors'),
    path('delete-visitor/<int:visitor_id>/', delete_visitor, name='delete_visitor'),
    path('employees/export/<str:file_format>/',export_employees,name='export_employees'),
    path('get-designations/',get_designations,name='get_designations'),
    path('departments/', department_view, name='departments_page'),
    path('designations/', designation_view, name='designations_page'),
    path('gatekeeper/',gatekeeper_view,name='gatekeepers_page'),
    path('export-gatekeepers/<str:file_format>/',export_gatekeepers,name='export_gatekeepers'),
    path('gatekeeper-permissions/',gatekeeper_permissions_view,name='gatekeeper_permissions'),
    path('visitor-types/', master_view, name='visitor_types_page'),
    
    path('reports/',report_view,name='reports_page'),
    path('settings/',setting_view,name='setting_page'),
    path('login/',login_view,name='login_page'),
    path('support/', support_view, name='support_page'),
    path('logout/', logout_view, name='logout_page'),
    path("admin-profile/",admin_profile_view,name="admin_profile"),
    path("notifications/mark-all-read/",mark_all_notifications_read,name="mark_all_notifications_read"),
    path('pending-visitor-approvals/',pending_visitor_approvals,name='pending_visitor_approvals'),
    path('approve-visitor/<int:visitor_id>/',approve_visitor,name='approve_visitor'),
    path('reject-visitor/<int:visitor_id>/',reject_visitor,name='reject_visitor'),
        # Forgot Password
    path(
        'forgot-password/',
        auth_views.PasswordResetView.as_view(
            template_name='registration/password_reset_form.html',
            email_template_name='registration/password_reset_email.html',
            subject_template_name='registration/password_reset_subject.txt',
            success_url='/password-reset/done/'
        ),
        name='password_reset'
    ),

    # Email Sent Confirmation
    path(
        'password-reset/done/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='registration/password_reset_done.html'
        ),
        name='password_reset_done'
    ),

    # Set New Password
    path(
        'reset/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='registration/password_reset_confirm.html',
            success_url='/reset/done/'
        ),
        name='password_reset_confirm'
    ),

    # Password Reset Complete
    path(
        'reset/done/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='registration/password_reset_complete.html'
        ),
        name='password_reset_complete'
    ),
    
    path(
    'forgot-password/',
    forgot_password_view,
    name='forgot_password'
),

    path(
    'reset-password/<uidb64>/<token>/',
    reset_password_view,
    name='reset_password'
),
]