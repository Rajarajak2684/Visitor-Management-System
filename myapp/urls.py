from django.urls import path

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
    # Custom Forgot Password
path(
    'forgot-password/',
    forgot_password_view,
    name='forgot_password'
),

# Custom Reset Password
path(
    'reset-password/<uidb64>/<token>/',
    reset_password_view,
    name='reset_password'
),
]