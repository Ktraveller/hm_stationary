import re

from django.contrib.auth import authenticate, login
from django.contrib import messages
from django.shortcuts import redirect, render
from django.db.models import Q
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.http import JsonResponse
from django.http import HttpResponse
from django.contrib.auth.models import Group

from django.contrib.auth.decorators import login_required
from django.contrib.auth import update_session_auth_hash
from django.http import JsonResponse

from django.contrib.auth import get_user_model
from django.urls import reverse
User = get_user_model()
from django.views.decorators.csrf import csrf_exempt

from stationary_system.models.stationary import StationaryProfile
from django.contrib import messages
from django.contrib.auth.hashers import make_password
from django.shortcuts import render, get_object_or_404
from django.shortcuts import get_object_or_404, redirect



CustomUser = get_user_model()

# login for admin
def login_page_admin(request):
    if request.method == 'POST':
        identifier = request.POST.get('username').strip()
        password = request.POST.get('password').strip()
        user = None

        # Admin: first superuser
        admin_user = CustomUser.objects.filter(is_superuser=True).first()
        if admin_user and admin_user.username == identifier:
            user = authenticate(request, username=admin_user.username, password=password)

        if user:
            login(request, user)

            # redirect based on type
            if user.is_superuser:
                return redirect("admin_dashboard")
            
        else:
            messages.error(request, "Invalid credentials!")

    return render(request, "admin/login_admin.html")



# login for stationary
def login_page_stationary(request):
    if request.method == "POST":
        stationary_id = request.POST.get("username", "").strip()
        password = request.POST.get("password", "").strip()

        user = authenticate(request, username=stationary_id, password=password)

        if user:
            if user.groups.filter(name='stationary').exists():
                login(request, user)
                return JsonResponse({
                    "status": "success",
                    "message": "Login successful! Welcome.",
                    "redirect_url": reverse('stationary_dashboard')  # use path name here
                })
            else:
                return JsonResponse({
                    "status": "error",
                    "message": "You do not have permission to login as stationary."
                })
        else:
            return JsonResponse({
                "status": "error",
                "message": "Invalid stationary ID or password."
            })

    # For GET requests, just render the template normally
    return render(request, "stationary/login_stationary.html")


    


# login and signup for customer
def format_phone(phone):
    phone = phone.replace(" ", "").strip()

    # Remove leading 0
    if phone.startswith("0"):
        phone = phone[1:]

    return phone

# signup for customer
def signup(request):
    if request.method == "POST":
        phone = request.POST.get("phone", "").strip()
        password = request.POST.get("password", "")

        phone = format_phone(phone)

        # ✅ Validate phone
        if not phone.isdigit() or len(phone) != 9:
            return JsonResponse({
                "status": "error",
                "message": "Phone number must be exactly 9 digits"
            })

        # ✅ Check if already exists
        if CustomUser.objects.filter(phone=phone).exists():
            return JsonResponse({
                "status": "error",
                "message": "Phone number already registered"
            })

        # ✅ Create user
        user = CustomUser.objects.create_user(
            username=phone,   # use phone as username
            phone=phone,
            password=password
        )

        # ✅ Add to group
        group = Group.objects.get(name='customer')
        user.groups.add(group)

        # ✅ Login user
        login(request, user)

        return JsonResponse({
            "status": "success",
            "message": "Signup successful!",
            "redirect": reverse('customer_dashboard')
        })

    return JsonResponse({
        "status": "error",
        "message": "Invalid request"
    })


# signup for customer in demo page
def signup_demo(request):
    if request.method == "POST":
        phone = request.POST.get("phone", "").strip()
        password = phone

        phone = format_phone(phone)

        # ✅ Validate phone
        if not phone.isdigit() or len(phone) != 9:
            return render(request, 'customer/dashboard_d.html', {
                'error': 'Phone number must be exactly 9 digits'
            })

        # ✅ Check if already exists
        if CustomUser.objects.filter(phone=phone).exists():
            return render(request, 'customer/dashboard_d.html', {
                'error': 'Phone number already registered - use it to Login'
            })


        # ✅ Create user
        user = CustomUser.objects.create_user(
            username=phone,   # use phone as username
            phone=phone,
            password=password
        )

        # ✅ Add to group
        group = Group.objects.get(name='customer')
        user.groups.add(group)

        # ✅ Login user
        login(request, user)

        # Direct to dashboard
        return redirect('customer_dashboard')

    return render(request, 'customer/dashboard_d.html', {
        'error': 'Invalid request'
    })



# Password reset
def reset_password(request):
    if request.method == "POST":
        phone = request.POST.get("phone", "").strip()

        phone = format_phone(phone)

        # ✅ Check if already exists
        if CustomUser.objects.filter(phone=phone).exists():

            user = CustomUser.objects.get(phone=phone)
            password = phone[:4]
            user.set_password(password)
            user.save()

            return render(request, 'customer/login_customer.html', {
                'phone': phone,
                'password': phone[:4]
            })
            
        else:
            return render(request, 'customer/login_customer.html', {
                'phone_notexist': "yes"
            })


        

# login for customer
def login_customer(request):
    if request.user.is_authenticated:
        return redirect('customer_dashboard')

    if request.method == "POST":
        phone = request.POST.get("phone", "").strip()

        phone = format_phone(phone)

        # Validate phone (must be 9 digits)
        if not phone.isdigit() or len(phone) != 9:
            return JsonResponse({
                "status": "error",
                "message": "Phone number must be exactly 9 digits"
            })

        try:
            user_obj = CustomUser.objects.get(phone=phone)
        except CustomUser.DoesNotExist:
            return JsonResponse({
                "status": "error",
                "message": "Invalid phone or password"
            })
        login(request, user_obj, backend='django.contrib.auth.backends.ModelBackend')
        return JsonResponse({
            "status": "success",
            "message": "Login successful!",
            "redirect": reverse('customer_dashboard')
        })

    return render(request, "customer/quick-login.html")



# change password
@login_required
@csrf_exempt
def change_password(request):
    if request.method == "POST":
        old_password = request.POST.get("old_password", "").strip()
        new_password = request.POST.get("new_password", "").strip()

        user = request.user

        # Check old password
        if not user.check_password(old_password):
            return JsonResponse({
                "status": "error",
                "message": "Current password is incorrect"
            })

        # Validate new password (basic)
        if len(new_password) < 4:
            return JsonResponse({
                "status": "error",
                "message": "Password must be at least 4 characters"
            })

        # Set new password
        user.set_password(new_password)
        user.save()

        # Keep user logged in after password change
        update_session_auth_hash(request, user)

        return JsonResponse({
            "status": "success",
            "message": "Password changed successfully!"
        })

    return JsonResponse({
        "status": "error",
        "message": "Invalid request"
    })


def reset_password_stationery(request):
    if request.method == "POST":
        stationary = request.POST.get("stationery_id", "").strip()

        stationary_profile = get_object_or_404(User, username=stationary)
        profile = get_object_or_404(StationaryProfile, user=stationary_profile)

        stationary_profile.set_password(stationary)
        stationary_profile.save()

        return render(request, 'admin/stationary.html', { 
            'success': 'yes', 
            "user": stationary_profile,
            "profile": profile 
        })



# logout
def stationary_logout(request):
    logout(request)
    return redirect('login_page_stationary')

def admin_logout(request):
    logout(request)
    return redirect('login_page_admin')

def customer_logout(request):
    logout(request)
    return redirect('login_page_customer')




def ping(request):
    return HttpResponse("OK")