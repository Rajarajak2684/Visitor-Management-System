
import os
import sys
from pathlib import Path

# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

# Django settings
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'myproject.settings')

import django
django.setup()

# Import models AFTER django.setup()
from django.contrib.auth.models import User
from myapp.models import AdminProfile

old_email = input("Enter current Admin email: ").strip()
new_email = input("Enter new Admin email: ").strip().lower()

if not new_email:
    print("New email cannot be empty.")

elif User.objects.filter(email__iexact=new_email).exclude(
    username=old_email
).exists():
    print("This email is already used by another account.")

else:
    admin = User.objects.filter(
        email__iexact=old_email,
        is_staff=True
    ).first()

    if not admin:
        print("Admin account not found.")

    else:
        admin.email = new_email
        admin.username = new_email
        admin.save()

        profile = AdminProfile.objects.filter(pk=1).first()

        if profile:
            profile.email = new_email
            profile.save()

        print("Admin email updated successfully!")
