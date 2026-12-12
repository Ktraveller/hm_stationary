from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.db.models import Count
from django.contrib.auth import login
from django.contrib.auth.models import Group
from django.db import transaction
from django.urls import reverse
from stationary_system.models.accounts import Notification
from stationary_system.models.stationary import StationaryProfile
from stationary_system.models.activity import Activity
from stationary_system.models.activity import DocumentFormat
from stationary_system.models.uploaded import UploadedFile
from stationary_system.models.payments import CustomerEarns
from django.db.models import Sum

User = get_user_model()


def format_customer_phone(phone):
    phone = (phone or "").replace(" ", "").strip()
    if phone.startswith("0"):
        phone = phone[1:]
    return phone


def quick_customer_home(request):
    stations = StationaryProfile.objects.prefetch_related("areas").order_by("stationary_name")

    if request.method == "POST":
        phone = format_customer_phone(request.POST.get("phone", "").strip())
        files = request.FILES.getlist("files")
        activity_type = request.POST.get("activity_type", "").strip()
        stationary_id = request.POST.get("stationary_id", "").strip()

        if not files:
            return JsonResponse({"success": False, "error": "Please upload at least one document."})
        if activity_type not in ("printing", "typing", "editing", "typing and editing"):
            return JsonResponse({"success": False, "error": "Please choose a service."})
        if not StationaryProfile.objects.filter(id=stationary_id).exists():
            return JsonResponse({"success": False, "error": "Please choose a stationery."})

        if not request.user.is_authenticated:
            if not phone.isdigit() or len(phone) != 9:
                return JsonResponse({"success": False, "error": "Enter a valid 9-digit WhatsApp number."})

            user = User.objects.filter(phone=phone).first()
            if user is None:
                user = User.objects.create_user(
                    username=phone,
                    phone=phone,
                    password=phone,
                )
                group, _ = Group.objects.get_or_create(name="customer")
                user.groups.add(group)
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")

        user = request.user

        try:
            with transaction.atomic():
                last = Activity.objects.order_by("-id").first()
                last_num = int(last.activity_id.split("-")[1]) if last and last.activity_id else 0
                new_id = f"CA-{last_num + 1:04d}"
                while Activity.objects.filter(activity_id=new_id).exists():
                    last_num += 1
                    new_id = f"CA-{last_num + 1:04d}"

                profile = StationaryProfile.objects.get(id=stationary_id)
                activity = Activity.objects.create(
                    activity_id=new_id,
                    stationary_profile=profile,
                    activity_type=activity_type,
                    costs=0,
                    user=user,
                    status="waiting",
                )

                for uploaded in files:
                    UploadedFile.objects.create(file=uploaded, activity=activity)

                DocumentFormat.objects.create(
                    activity=activity,
                    font_family=request.POST.get("font_family", "Times New Roman"),
                    font_size=request.POST.get("font_size", "12"),
                    text_alignment=request.POST.get("text_alignment", "Left"),
                    other_details=request.POST.get("other_details", ""),
                )

                Notification.objects.create(
                    user=profile.user,
                    activity=activity,
                    message=f"New {activity_type} request {activity.activity_id}",
                )

        except Exception as exc:
            return JsonResponse({"success": False, "error": str(exc)})

        return JsonResponse({
            "success": True,
            "next_url": reverse("preview_activity", args=[activity.activity_id]),
        })

    return render(request, "customer/quick-home.html", {
        "stations": stations,
    })


@login_required(login_url='login_page_customer')
def customer_dashboard(request):
    # Get all user activities
    activities = Activity.objects.filter(user=request.user).order_by('-sent_date')[:10]  # Get the latest 10 activities

    # Give customer total earnings
    customer_earn = CustomerEarns.objects.filter(user=request.user).aggregate(
        total_amount=Sum('amount')
    )

    amount = customer_earn['total_amount'] or 0
           
    return render(request, 'customer/dashboard.html', {
        'activities': activities,
        'amount': amount
    })


# Demo dashboard
def customer_dashboard_demo(request):
    return render(request, 'customer/dashboard_d.html')


# more services
@login_required(login_url='login_page_customer') 
def more_services(request):
    return render(request, 'customer/more-services.html')


# payment page
@login_required(login_url='login_page_customer') 
def make_payment(request, activity):
    activity = get_object_or_404(Activity, activity_id=activity, user=request.user)
    return render(request, 'customer/payment.html', {'activity': activity})


# Withdraw request
@login_required(login_url='login_page_customer') 
def withdraw_request(request):
    customer_earn = CustomerEarns.objects.filter(user=request.user).aggregate(
        total_amount=Sum('amount')
    )

    amount = customer_earn['total_amount'] or 0
    return render(request, 'customer/withdraw_request.html', { 'amount': amount })



# implementation pages
@login_required(login_url='login_page_customer') 
def implementation(request):
    return render(request, 'customer/implementation.html')

# profile customer
@login_required(login_url='login_page_customer') 
def profile(request):
    return render(request, 'customer/profile.html')
    

# help
def help(request):
    return render(request, 'customer/help.html')

# demo pages
def demo(request):
    return render(request, 'customer/demo/dashboard.html')
