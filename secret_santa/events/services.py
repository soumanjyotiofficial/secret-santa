"""Business logic for Secret Santa events: reading the employee list, creating
employee accounts, invite links and the name draw."""
import csv
import io
import random
import re

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .models import EventMember

User = get_user_model()
MIN_MEMBERS = 3
MAX_UPLOAD_BYTES = 2 * 1024 * 1024

# Accepted spellings for each column in the uploaded sheet.
HEADER_ALIASES = {
    "first_name": {"first name", "firstname", "first", "given name"},
    "last_name": {"last name", "lastname", "last", "surname", "family name"},
    "email": {"email address", "email", "e-mail", "email id", "mail", "work email"},
    "phone": {"phone number", "phone", "mobile", "mobile number", "contact", "contact number", "phone no"},
    "name": {"name", "full name", "employee name"},
}


class DrawError(Exception):
    pass


def _norm(header):
    return re.sub(r"[\s_]+", " ", str(header or "").strip().lower())


def _read_rows(uploaded):
    """Return the sheet as a list of lists of strings (header row first)."""
    name = uploaded.name.lower()
    if uploaded.size > MAX_UPLOAD_BYTES:
        raise ValidationError("The file is larger than 2 MB.")
    if name.endswith(".csv"):
        raw = uploaded.read()
        for enc in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        return [row for row in csv.reader(io.StringIO(text))]
    if name.endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook

        try:
            wb = load_workbook(uploaded, read_only=True, data_only=True)
        except Exception:
            raise ValidationError("Couldn't open that Excel file. Save it as .xlsx or .csv and try again.")
        ws = wb.active
        rows = [["" if v is None else str(v).strip() for v in row] for row in ws.iter_rows(values_only=True)]
        wb.close()
        return rows
    raise ValidationError("Upload a .csv or .xlsx file.")


def parse_employee_file(uploaded):
    """Read an uploaded employee list.

    Returns (employees, errors). Each employee is a dict with first_name,
    last_name, email and phone. Errors name the row so the representative can fix it.
    """
    rows = [r for r in _read_rows(uploaded) if any(str(c).strip() for c in r)]
    if not rows:
        return [], ["The file is empty."]
    header = [_norm(h) for h in rows[0]]
    col = {}
    for key, aliases in HEADER_ALIASES.items():
        for i, h in enumerate(header):
            if h in aliases:
                col[key] = i
                break
    if "email" not in col:
        return [], ["Couldn't find an email column. The first row should have headers: "
                    "first name, last name, email address, phone number."]
    if "first_name" not in col and "name" not in col:
        return [], ["Couldn't find a first name column (or a full name column)."]

    def cell(row, key):
        i = col.get(key)
        return str(row[i]).strip() if i is not None and i < len(row) else ""

    employees, errors = [], []
    for n, row in enumerate(rows[1:], start=2):
        first, last = cell(row, "first_name"), cell(row, "last_name")
        if not first and cell(row, "name"):
            parts = cell(row, "name").split(None, 1)
            first, last = parts[0], (parts[1] if len(parts) > 1 else last)
        employees.append({
            "first_name": first, "last_name": last,
            "email": cell(row, "email").lower(), "phone": cell(row, "phone"),
            "row": f"Row {n}",
        })
    return employees, errors


def clean_employees(employees):
    """Validate and de-duplicate employees from the file and the manual rows."""
    cleaned, errors, seen = [], [], set()
    for e in employees:
        where = e.get("row", "Row")
        phone = re.sub(r"[^\d+]", "", e.get("phone", ""))[:15]
        if not e["first_name"]:
            errors.append(f"{where}: first name is missing.")
            continue
        try:
            validate_email(e["email"])
        except ValidationError:
            errors.append(f"{where}: “{e['email'] or 'blank'}” isn't a valid email address.")
            continue
        if e["email"] in seen:
            errors.append(f"{where}: {e['email']} appears more than once.")
            continue
        seen.add(e["email"])
        cleaned.append({**e, "phone": phone, "first_name": e["first_name"][:50], "last_name": e["last_name"][:50]})
    return cleaned, errors


def _unique_username(email):
    base = re.sub(r"[^a-z0-9_.]", "", email.split("@")[0].lower())[:45] or "santa"
    name, n = base, 1
    while User.objects.filter(username__iexact=name).exists():
        n += 1
        name = f"{base}{n}"
    return name


def get_or_create_employee(e):
    """Find an employee account by email, or create one without a password.
    New accounts set their own password through the invite link."""
    user = User.objects.filter(email__iexact=e["email"]).first()
    if user:
        changed = []
        for field, key in (("first_name", "first_name"), ("last_name", "last_name"), ("phone_number", "phone")):
            if not getattr(user, field) and e.get(key):
                setattr(user, field, e[key])
                changed.append(field)
        if changed:
            user.save(update_fields=changed)
        return user, False
    user = User(
        username=_unique_username(e["email"]), email=e["email"],
        first_name=e["first_name"], last_name=e["last_name"], phone_number=e.get("phone", ""),
    )
    user.set_unusable_password()
    user.save()
    return user, True


@transaction.atomic
def add_members(event, employees):
    """Add employees to an event. Returns the list of newly added EventMembers."""
    added = []
    for e in employees:
        user, _ = get_or_create_employee(e)
        member, created = EventMember.objects.get_or_create(event=event, user=user)
        if created:
            added.append(member)
    return added


def invite_url(request, user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    return request.build_absolute_uri(reverse("accept_invite", args=[uid, token]))


def send_invites(request, event, members):
    sent = 0
    login_url = request.build_absolute_uri(reverse("login_page"))
    for m in members:
        u = m.user
        if u.has_joined:
            action = f"Log in with your existing account to see your Secret Santa page:\n{login_url}"
        else:
            action = f"Set your password and join here:\n{invite_url(request, u)}"
        body = (
            f"Hi {u.display_name},\n\n"
            f"You've been added to {event.title} for {event.company_name} – {event.department}.\n\n"
            f"{action}\n\n"
            + (f"Budget: {event.budget}\n" if event.budget else "")
            + (f"Gift exchange: {event.exchange_date:%d %b %Y}\n" if event.exchange_date else "")
            + "\nAdd your wishlist so your Secret Santa knows what you'd love. 🎄"
        )
        sent += send_mail(f"🎅 You're invited: {event.title}", body, settings.DEFAULT_FROM_EMAIL,
                          [u.email], fail_silently=True)
    return sent


def make_assignments(people, rng=None):
    """Return {giver: receiver} as one circle: A → B → C → … → A.

    Everyone is the Secret Santa of the next person in the circle, so each person gives
    exactly one gift, gets exactly one Secret Santa, and nobody gets themselves. The
    circle's order is shuffled first; otherwise sign-up order would give away who is
    whose Secret Santa."""
    people = list(people)
    if len(people) < MIN_MEMBERS:
        raise DrawError(f"You need at least {MIN_MEMBERS} members to assign Secret Santas.")
    (rng or random.SystemRandom()).shuffle(people)
    return {people[i]: people[(i + 1) % len(people)] for i in range(len(people))}


@transaction.atomic
def run_draw(event):
    members = list(event.members.select_for_update())
    pairs = make_assignments(members)
    event.members.update(giftee=None, has_revealed=False)
    for giver, receiver in pairs.items():
        giver.giftee = receiver
        giver.has_revealed = False
        giver.save(update_fields=["giftee", "has_revealed"])
    event.drawn_at = timezone.now()
    event.save(update_fields=["drawn_at"])
    return pairs


@transaction.atomic
def reset_draw(event):
    from chat.models import ChatMessage

    ChatMessage.objects.filter(santa__event=event).delete()
    event.members.update(giftee=None, has_revealed=False)
    event.drawn_at = None
    event.save(update_fields=["drawn_at"])


def send_draw_emails(request, event):
    url = request.build_absolute_uri(reverse("member_page", args=[event.pk]))
    sent = 0
    for m in event.members.select_related("user"):
        body = (
            f"Ho ho ho, {m.display_name}!\n\nNames have been drawn for {event.title} "
            f"({event.company_name} – {event.department}).\n\n"
            f"Log in and unwrap your gift box to see who you're Secret Santa for:\n{url}\n\n"
            "You can also chat anonymously with your giftee, and send wishes to your own Secret Santa. 🎁"
        )
        sent += send_mail(f"🎁 Names drawn for {event.title}", body, settings.DEFAULT_FROM_EMAIL,
                          [m.user.email], fail_silently=True)
    return sent
