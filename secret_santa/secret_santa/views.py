from django.apps import apps
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

User = get_user_model()
COMPANY_DB = apps.get_model("chat", "Corporate_DB")
Event = apps.get_model("events", "Event")
EventMember = apps.get_model("events", "EventMember")


def home(request):
    stats = {
        "companies": COMPANY_DB.objects.values("company_name").distinct().count(),
        "events": Event.objects.count(),
        "santas": EventMember.objects.count(),
    }
    return render(request, "home.html", {"stats": stats})


def registration(request):
    if request.user.is_authenticated:
        return redirect("home")
    data = {k: request.POST.get(k, "").strip() for k in ("username", "email", "phone", "first_name", "last_name")}
    if request.method == "POST":
        password1 = request.POST.get("password", "")
        password2 = request.POST.get("password2", "")
        errors = []
        if not data["username"]:
            errors.append("Username is needed")
        elif User.objects.filter(username__iexact=data["username"]).exists():
            errors.append("That username is taken")
        try:
            validate_email(data["email"])
            if User.objects.filter(email__iexact=data["email"]).exists():
                errors.append("An account with this email already exists. Log in instead.")
        except ValidationError:
            errors.append("Enter a valid email address")
        if not data["phone"]:
            errors.append("Phone number is needed")
        if password1 != password2:
            errors.append("Passwords do not match")
        else:
            try:
                validate_password(password1, User(username=data["username"], email=data["email"]))
            except ValidationError as e:
                errors += e.messages
        if errors:
            for e in errors:
                messages.error(request, e)
            return render(request, "registration.html", {"data": data})
        user = User.objects.create_user(
            username=data["username"], email=data["email"].lower(), password=password1,
            phone_number=data["phone"], first_name=data["first_name"], last_name=data["last_name"],
            is_representative=True,
        )
        login(request, user, backend="Account.backends.EmailOrUsernameBackend")
        messages.success(request, "Registration successful! Now register your organization to get its code. 🎄")
        return redirect("event_create")
    return render(request, "registration.html", {"data": data})


def login_page(request):
    nxt = request.GET.get("next") or request.POST.get("next") or ""
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        if not username or not password:
            messages.error(request, "Email/username and password are needed")
        else:
            user = authenticate(request, username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f"Welcome back, {user.display_name}! 🎅")
                if nxt and url_has_allowed_host_and_scheme(nxt, {request.get_host()}):
                    return redirect(nxt)
                return redirect("my_events" if user.is_representative else "my_santa")
            messages.error(request, "Wrong email/username or password. New employees: sign up with "
                                    "your organization code first.")
    return render(request, "login.html", {"next": nxt})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You've logged out. Merry Christmas! 🎄")
    return redirect("home")


def view_corprate_database(request):
    directory = {}
    for c, d in COMPANY_DB.objects.order_by("company_name", "department_name").values_list(
        "company_name", "department_name"
    ):
        c, d = c.strip(), d.strip()
        if c and d and d not in directory.setdefault(c, []):
            directory[c].append(d)
    companies = [{"name": c, "departments": ds} for c, ds in directory.items()]
    return render(request, "Corporatebase.html", {"companies": companies, "total": len(companies)})
