from django.db import models
from django.conf import settings

# Create your models here.
class VisitorType(models.Model):

    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
    ]
    visitor_type_name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=10,choices=STATUS_CHOICES,default='Active')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.visitor_type_name

    class Meta:
        ordering = ['visitor_type_name']
        

class Department(models.Model):

    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
    ]

    department_name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='Active'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.department_name

    class Meta:
        ordering = ['department_name']
        


class Designation(models.Model):

    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
    ]

    designation_name = models.CharField(max_length=100)

    department = models.ForeignKey(
    Department,
    on_delete=models.PROTECT,blank=True, null=True,
    related_name='designations'
)

    description = models.TextField(blank=True, null=True)

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='Active'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.designation_name

    class Meta:
        ordering = ['designation_name']
        constraints = [
            models.UniqueConstraint(
                fields=['designation_name', 'department'],
                name='unique_designation_per_department'
            )
        ]


class Gatekeeper(models.Model):

    GENDER_CHOICES = [
        ('Male', 'Male'),
        ('Female', 'Female'),
        ('Other', 'Other'),
    ]

    SHIFT_CHOICES = [
        ('Morning', 'Morning'),
        ('Evening', 'Evening'),
        ('Night', 'Night'),
    ]

    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
    ]

    
    
    photo = models.ImageField(
    upload_to='gatekeepers/',
    blank=True,
    null=True
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='gatekeeper_profile')
    employee_profile = models.OneToOneField(
        'Employee',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='gatekeeper_account'
    )
    
    name = models.CharField(max_length=100)
    employee_id = models.CharField(max_length=30, unique=True)
    mobile = models.CharField(max_length=15)
    email = models.EmailField(blank=True, null=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES)

    assigned_gate = models.CharField(
    max_length=30,
    default='Main Gate')

    shift = models.CharField(
        max_length=20,
        choices=SHIFT_CHOICES
    )

    joining_date = models.DateField()
    address = models.TextField(blank=True, null=True)

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='Active'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['name']
        
class Employee(models.Model):

    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
    ]

    employee_name = models.CharField(max_length=100)
    employee_id = models.CharField(max_length=30, unique=True)

    email = models.EmailField(unique=True)
    mobile = models.CharField(max_length=15)

    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name='employees'
    )

    designation = models.ForeignKey(
        Designation,
        on_delete=models.PROTECT,
        related_name='employees'
    )

    joining_date = models.DateField()
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='Active'
    )

    address = models.TextField(blank=True, null=True)
    photo = models.ImageField(
        upload_to='employees/',
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.employee_name

    class Meta:
        ordering = ['-created_at']


class Visitor(models.Model):

    STATUS_CHOICES = [
        ('Waiting for Approval', 'Waiting for Approval'),
        ('Pending', 'Pending'),
        ('Inside', 'Inside'),
        ('Checked Out', 'Checked Out'),
    ]

    visitor_id = models.CharField(max_length=30, unique=True, blank=True)
    visitor_name = models.CharField(max_length=100)
    mobile = models.CharField(max_length=15)
    email = models.EmailField(blank=True, null=True)

    visitor_type = models.ForeignKey(
        VisitorType,
        on_delete=models.PROTECT
    )

    address = models.TextField(blank=True, null=True)

    employee = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT
    )

    purpose = models.CharField(max_length=100)
    visit_date = models.DateField()
    entry_time = models.TimeField()
    expected_exit_time = models.TimeField(blank=True, null=True)
    exit_time = models.TimeField(blank=True, null=True)
    vehicle_number = models.CharField(max_length=20, blank=True, null=True)
    
    status = models.CharField(
        max_length=25,
        choices=STATUS_CHOICES,
        default='Inside'
    )
    
    approval_status = models.CharField(
        max_length=20,
        choices=[
            ('Pending', 'Pending'),
            ('Approved', 'Approved'),
            ('Rejected', 'Rejected'),
        ],
        default='Pending'
    )

    approved_by = models.CharField(max_length=150, blank=True, null=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    rejection_reason = models.TextField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

   
    def save(self, *args, **kwargs):

        # Generate ID only for new visitors
        if not self.visitor_id:

            # Get prefix from System Settings
            settings_obj = SystemSettings.objects.filter(pk=1).first()

            prefix = (
                settings_obj.visitor_id_prefix
                if settings_obj and settings_obj.visitor_id_prefix
                else "VIS-"
            )

            # Save first to generate database ID
            super().save(*args, **kwargs)

            # Generate visitor ID using primary key
            self.visitor_id = f"{prefix}{self.pk:04d}"

            # Update only visitor_id
            Visitor.objects.filter(pk=self.pk).update(
                visitor_id=self.visitor_id
            )

        else:
            super().save(*args, **kwargs)


    def __str__(self):
        return self.visitor_name

    class Meta:
        ordering = ['-created_at']       
        
class GatekeeperPermission(models.Model):

    gatekeeper = models.OneToOneField(
        Gatekeeper,
        on_delete=models.CASCADE,
        related_name='permissions'
    )

    sidebar_permissions = models.JSONField(default=list)
    
    widget_permissions = models.JSONField(default=list)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.gatekeeper.name} Permissions"
    
class AdminProfile(models.Model):
    name = models.CharField(max_length=100, default="Administrator")
    email = models.EmailField(default="admin@gmail.com")
    mobile = models.CharField(max_length=15, blank=True)
    photo = models.ImageField(
        upload_to="admin_profiles/",
        blank=True,
        null=True
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class AdminNotification(models.Model):
    title = models.CharField(max_length=150)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title
    

class SystemSettings(models.Model):

    # Company Profile
    company_name = models.CharField(max_length=150, default="VisitorDesk Organization")
    company_email = models.EmailField(blank=True, default="admin@visitor.com")
    contact_number = models.CharField(max_length=20, blank=True)
    website = models.URLField(blank=True)
    company_address = models.TextField(blank=True)

    # General Settings
    timezone = models.CharField(max_length=50, default="Asia/Kolkata")
    date_format = models.CharField(max_length=20, default="DD-MM-YYYY")
    default_visitor_status = models.CharField(max_length=20, default="Inside")
    visitor_id_prefix = models.CharField(max_length=20, default="VIS-")

    # Notifications
    notify_new_visitor = models.BooleanField(default=True)
    notify_checkin = models.BooleanField(default=True)
    notify_checkout = models.BooleanField(default=False)
    
    auto_logout = models.BooleanField(default=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.company_name
    
class SupportTicket(models.Model):

    STATUS_CHOICES = [
        ('Open', 'Open'),
        ('In Progress', 'In Progress'),
        ('Resolved', 'Resolved'),
        ('Closed', 'Closed'),
    ]

    subject = models.CharField(max_length=200)
    message = models.TextField()
    email = models.EmailField()
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Open'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.subject
    

from django.utils import timezone


class VisitorPass(models.Model):

    PASS_TYPE_CHOICES = [
        ('Internship', 'Internship'),
        ('Contractor', 'Contractor'),
        ('Trainee', 'Trainee'),
        ('Long-Term Guest', 'Long-Term Guest'),
        ('Vendor', 'Vendor'),
    ]

    pass_number = models.CharField(max_length=30, unique=True, blank=True)
    full_name = models.CharField(max_length=100,blank=True, null=True)
    mobile = models.CharField(max_length=15, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    pass_type = models.CharField(
        max_length=30,
        choices=PASS_TYPE_CHOICES,
        default='Internship'
    )
    organization = models.CharField(
        max_length=150,
        blank=True,
        null=True,
        help_text='College / Company Name'
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    mentor_or_host = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    valid_from = models.DateField(blank=True, null=True)
    valid_until = models.DateField(blank=True, null=True)
    purpose = models.CharField(max_length=255, blank=True, null=True)
    photo = models.ImageField(upload_to='passes/', blank=True, null=True)
    created_at = models.DateTimeField(default=timezone.now)
    
    def save(self, *args, **kwargs):
        if not self.pass_number:
            # Current year ke last 2 digits (e.g., 2026 -> 26)
            year_suffix = timezone.localdate().strftime('%y')
            last_pass = VisitorPass.objects.order_by('-id').first()
            next_num = (last_pass.id + 1) if last_pass else 1
            self.pass_number = f"CT-{next_num:04d}-{year_suffix}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.pass_number} - {self.full_name}"

    class Meta:
        ordering = ['-created_at']       
        
class DepartmentHead(models.Model):

    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='department_head_profile'
    )
    department = models.OneToOneField(
        Department,
        on_delete=models.CASCADE,
        related_name='department_head'
    )
    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name='headed_departments'
    )
    assigned_date = models.DateField(auto_now_add=True)
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='Active'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.employee.employee_name} - Head of {self.department.department_name}"

    class Meta:
        ordering = ['department__department_name']
        
class HODNotification(models.Model):
    department_head = models.ForeignKey(
        DepartmentHead,
        on_delete=models.CASCADE,
        related_name='notifications'
    )
    title = models.CharField(max_length=150)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.department_head.department.department_name} - {self.title}"