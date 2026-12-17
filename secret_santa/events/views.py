import csv
import re

from django.apps import apps
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from django.views.decorators.http import require_POST

from .models import AffiliateSettings, Event, EventMember, normalize_org_code
from .services import (
    MIN_MEMBERS, DrawError, _unique_username, invite_url,
    reset_draw, run_draw, send_draw_emails,
)

User = get_user_model()
COMPANY_DB = apps.get_model("chat", "Corporate_DB")


def _directory():
    """{company: [departments]} for the autocomplete on the event form."""
    data = {}
    for c, d in COMPANY_DB.objects.order_by("company_name", "department_name").values_list(
        "company_name", "department_name"
    ):
        if c.strip() and d.strip():
            data.setdefault(c.strip(), [])
            if d.strip() not in data[c.strip()]:
                data[c.strip()].append(d.strip())
    return data


def _host_event(request, pk):
    qs = Event.objects.all() if request.user.is_superuser else Event.objects.filter(representative=request.user)
    return get_object_or_404(qs, pk=pk)


def _require_representative(request):
    if not (request.user.is_representative or request.user.is_superuser):
        messages.error(request, "Only department representatives can create events. "
                                "Register as a representative with a separate account to host one.")
        return False
    return True


@login_required
def event_create(request):
    """Register an organization. The representative gets its unique organization code,
    which employees use to sign up."""
    if not _require_representative(request):
        return redirect("my_santa")
    form = {"title": "Secret Santa 2026", "company": "", "department": "",
            "budget": "", "exchange_date": "", "note": "", "join_myself": "on"}
    errors = []
    if request.method == "POST":
        form = {k: request.POST.get(k, "").strip() for k in form}
        if not form["company"]:
            errors.append("Enter your organization's name.")
        if not errors:
            entry = None
            if form["department"]:
                entry = COMPANY_DB.objects.filter(company_name__iexact=form["company"],
                                                  department_name__iexact=form["department"]).first()
                if entry is None:
                    entry = COMPANY_DB.objects.create(company_name=form["company"],
                                                      department_name=form["department"])
            event = Event.objects.create(
                representative=request.user, directory_entry=entry,
                company_name=entry.company_name if entry else form["company"][:200],
                department=entry.department_name if entry else "",
                title=form["title"][:150] or "Secret Santa", budget=form["budget"][:40],
                exchange_date=form["exchange_date"] or None, note=form["note"],
            )
            if form["join_myself"]:
                EventMember.objects.create(event=event, user=request.user)
            messages.success(request, f"🎄 {event.company_name} is registered. Your organization code is "
                                      f"{event.display_code}. Share it with your employees so they can sign up.")
            return redirect(event)

    return render(request, "secret_santa/event.html", {
        "form": form, "errors": errors, "directory": _directory(),
    })


def join_organization(request):
    """Employees sign up with the organization code. Someone already logged in just
    enters the code to join."""
    code_in = request.POST.get("code") or request.GET.get("code") or ""
    data = {k: request.POST.get(k, "").strip() for k in ("first_name", "last_name", "email", "phone")}
    data["code"] = code_in.strip()
    errors = []
    if request.method == "POST":
        event = Event.objects.filter(code=normalize_org_code(code_in)).first()
        if event is None:
            errors.append("That organization code doesn't match any organization. Check it with your representative.")
        elif event.is_drawn:
            errors.append(f"Secret Santas for {event.company_name} have already been assigned, so nobody new can join. "
                          "Ask your representative to reset the assignment first.")

        if request.user.is_authenticated:
            if not errors:
                _, created = EventMember.objects.get_or_create(event=event, user=request.user)
                if created:
                    messages.success(request, f"🎄 You've joined {event.company_name}! Add your wishlist below.")
                else:
                    messages.info(request, f"You're already in {event.company_name}.")
                return redirect("member_page", pk=event.pk)
        else:
            password1, password2 = request.POST.get("password", ""), request.POST.get("password2", "")
            if not data["first_name"]:
                errors.append("Enter your first name.")
            try:
                validate_email(data["email"])
                if User.objects.filter(email__iexact=data["email"]).exists():
                    errors.append("An account with this email already exists. Log in, then enter the "
                                  "organization code on your My Secret Santa page.")
            except ValidationError:
                errors.append("Enter a valid email address.")
            if password1 != password2:
                errors.append("Passwords do not match.")
            else:
                try:
                    validate_password(password1, User(username=data["email"], email=data["email"]))
                except ValidationError as e:
                    errors += e.messages
            if not errors:
                with transaction.atomic():
                    user = User.objects.create_user(
                        username=_unique_username(data["email"]), email=data["email"].lower(),
                        password=password1, first_name=data["first_name"][:50],
                        last_name=data["last_name"][:50], phone_number=re.sub(r"[^\d+]", "", data["phone"])[:15],
                    )
                    EventMember.objects.create(event=event, user=user)
                login(request, user, backend="Account.backends.EmailOrUsernameBackend")
                messages.success(request, f"Welcome, {user.display_name}! 🎄 You've joined {event.company_name}. "
                                          "Add your wishlist while you wait for Secret Santas to be assigned.")
                return redirect("member_page", pk=event.pk)
    return render(request, "account/join.html", {"data": data, "errors": errors})


def sample_employee_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="employee_list_template.csv"'
    w = csv.writer(response)
    w.writerow(["first name", "last name", "email address", "phone number"])
    w.writerow(["Asha", "Rao", "asha.rao@company.com", "9876543210"])
    w.writerow(["Ravi", "Kumar", "ravi.kumar@company.com", "9876543211"])
    w.writerow(["Neha", "Shah", "neha.shah@company.com", "9876543212"])
    return response


@login_required
def my_events(request):
    events = (Event.objects.filter(representative=request.user)
              .annotate(n=Count("members"), revealed=Count("members", filter=Q(members__has_revealed=True))))
    return render(request, "events/my_events.html", {"events": events})


@login_required
def event_detail(request, pk):
    event = _host_event(request, pk)
    members = list(event.members.select_related("user"))
    pending_links = {}
    if not event.is_drawn or any(not m.user.has_joined for m in members):
        for m in members:
            if not m.user.has_joined:
                pending_links[m.pk] = invite_url(request, m.user)
    for m in members:
        m.invite_link = pending_links.get(m.pk)
    joined = sum(m.user.has_joined for m in members)
    join_base = request.build_absolute_uri(reverse("join_organization"))
    return render(request, "events/event_detail.html", {
        "event": event, "members": members, "joined": joined,
        "join_base": join_base, "join_url": f"{join_base}?code={event.code}",
        "revealed": sum(m.has_revealed for m in members), "min_members": MIN_MEMBERS,
        "me_member": next((m for m in members if m.user == request.user), None),
    })


@login_required
@require_POST
def member_remove(request, pk, mid):
    event = _host_event(request, pk)
    if event.is_drawn:
        messages.error(request, "Reset the draw before removing people.")
        return redirect(event)
    m = get_object_or_404(EventMember, pk=mid, event=event)
    name = m.display_name
    m.delete()
    messages.info(request, f"Removed {name}.")
    return redirect(event)


@login_required
@require_POST
def event_draw(request, pk):
    event = _host_event(request, pk)
    try:
        run_draw(event)
    except DrawError as e:
        messages.error(request, str(e))
        return redirect(event)
    sent = send_draw_emails(request, event)
    messages.success(request, f"🎅 Secret Santas assigned to all {event.members.count()} members! "
                              f"{sent} were emailed to log in and unwrap their gift.")
    return redirect(event)


@login_required
@require_POST
def event_reset(request, pk):
    event = _host_event(request, pk)
    reset_draw(event)
    messages.info(request, "The assignment was reset and chats were cleared. New employees can join with the code again.")
    return redirect(event)


@login_required
@require_POST
def event_delete(request, pk):
    event = _host_event(request, pk)
    event.delete()
    messages.info(request, "Organization deleted.")
    return redirect("my_events")


# ---------- Employee side ----------

def accept_invite(request, uidb64, token):
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uidb64)))
    except (User.DoesNotExist, ValueError, TypeError, OverflowError):
        user = None
    if user is None or not default_token_generator.check_token(user, token):
        messages.error(request, "This invitation link has expired or was already used. "
                                "If you've set a password, just log in.")
        return redirect("login_page")
    form = SetPasswordForm(user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        login(request, user, backend="Account.backends.EmailOrUsernameBackend")
        messages.success(request, f"Welcome, {user.display_name}! 🎄 Add your wishlist below.")
        return redirect("my_santa")
    return render(request, "account/accept_invite.html", {"form": form, "invitee": user})


GIFT_IDEAS = [
    ("🎁", "Under ₹500", "Small, thoughtful gifts", "secret santa gifts under 500"),
    ("🎀", "Under ₹1,000", "The classic office budget", "secret santa gifts under 1000"),
    ("✨", "Under ₹2,000", "Something a bit special", "gifts under 2000"),
    ("☕", "Coffee & tea lovers", "Mugs, blends and brewing kits", "coffee tea gift set"),
    ("📚", "Books & journals", "Bestsellers, planners, notebooks", "books journal gift"),
    ("🖥️", "Desk & office", "Organisers, plants, lamps", "desk accessories gift"),
    ("🧴", "Self-care", "Candles, skincare, cosy socks", "self care gift set"),
    ("🍫", "Chocolates & treats", "Hampers and sweet boxes", "chocolate gift hamper"),
    ("🎲", "Games & puzzles", "Board games and fidget toys", "board games puzzles gift"),
    ("🎧", "Tech accessories", "Earbuds, chargers, gadgets", "tech gadgets gift"),
    ("🪴", "Home & decor", "Plants, frames, fairy lights", "home decor gift"),
    ("🎄", "Christmas specials", "Festive decor and stockings", "christmas gifts"),
]


def purchase_gifts(request):
    """Gift shopping page. Links go to Amazon with the affiliate tag set in admin.
    Logged-in members also see links for their own giftee's wishlist, and only
    once they have unwrapped it."""
    shop = AffiliateSettings.load()
    ideas = [{"icon": i, "title": t, "text": d, "url": shop.search_url(q)} for i, t, d, q in GIFT_IDEAS]
    giftees = []
    if request.user.is_authenticated:
        for m in (EventMember.objects.filter(user=request.user, has_revealed=True, giftee__isnull=False)
                  .select_related("event", "giftee__user")):
            links = shop.links_for(m)
            if links is None:  # still useful without the affiliate switched on
                items = [s.strip(" -•*\t") for s in re.split(r"[\n,;]+", m.giftee.wishlist or "")]
                links = {"items": [{"label": s[:80], "url": shop.search_url(s[:80])} for s in items if len(s) > 1][:8],
                         "browse": shop.browse_url(m.event.budget)}
            giftees.append({"member": m, "links": links})
    return render(request, "events/purchase_gifts.html", {
        "ideas": ideas, "giftees": giftees,
        "show_disclosure": bool(shop.affiliate_tag or shop.browse_link), "disclosure": shop.disclosure,
        "browse_all": shop.browse_link or shop.search_url("secret santa gifts"),
    })


@login_required
def my_santa(request):
    memberships = (EventMember.objects.filter(user=request.user)
                   .select_related("event", "giftee__user").order_by("-event__created_at"))
    return render(request, "events/my_santa.html", {"memberships": memberships})


def _my_membership(request, pk):
    return get_object_or_404(
        EventMember.objects.select_related("event", "giftee__user"), event_id=pk, user=request.user
    )


@login_required
def member_page(request, pk):
    me = _my_membership(request, pk)
    if request.method == "POST":
        me.wishlist = request.POST.get("wishlist", "").strip()[:1000]
        me.save(update_fields=["wishlist"])
        messages.success(request, "Wishlist saved — your Secret Santa can see it now. ✨")
        return redirect("member_page", pk=pk)
    has_santa = hasattr(me, "secret_santa") if me.event.is_drawn else False
    shop = AffiliateSettings.load().links_for(me) if me.has_revealed else None
    return render(request, "events/member_page.html", {
        "me": me, "event": me.event, "has_santa": has_santa, "shop": shop,
    })


@login_required
@require_POST
def member_reveal(request, pk):
    me = _my_membership(request, pk)
    if not me.giftee:
        return JsonResponse({"error": "Names haven't been drawn yet."}, status=400)
    if not me.has_revealed:
        me.has_revealed = True
        me.save(update_fields=["has_revealed"])
    g = me.giftee
    return JsonResponse({"name": g.display_name, "wishlist": g.wishlist,
                         "department": me.event.department,
                         "shop": AffiliateSettings.load().links_for(me)})
