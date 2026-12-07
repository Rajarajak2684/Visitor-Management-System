
import os
import sys
from pathlib import Path
import django
from getpass import getpass

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'myproject.settings')
django.setup()

from django.contrib.auth.models import User
from myapp.models import AdminProfile

profile = AdminProfile.objects.filter(pk=1).first()
email = profile.email if profile and profile.email else "admin@gmail.com"

if User.objects.filter(email__iexact=email).exists():
    print("Admin email already exists!")

else:
    password = getpass("Enter new Admin password: ")
    confirm_password = getpass("Confirm Admin password: ")

    if password != confirm_password:
        print("Password does not match!")

    elif len(password) < 8:
        print("Password must be at least 8 characters!")

    else:
        admin = User.objects.create_user(
            username=email,
            email=email,
            password=password
        )

        admin.is_staff = True
        admin.is_superuser = False
        admin.save()

        print("Admin account created successfully!")
