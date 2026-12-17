"""Secret Santa organizations.

An Event is one organization's Secret Santa: the representative registers it and
gets a unique organization code, and employees sign up with that code.

Moved here from secret_santa/models.py: models only get database tables when they
live inside an installed app, and the project package is not one.
"""
import re
import secrets

from django.conf import settings
from django.db import models
from django.urls import reverse

# No 0/O or 1/I/L so the code is easy to read out and type.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8


def new_org_code():
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def normalize_org_code(raw):
    """Accept codes typed in any case, with spaces or dashes."""
    return re.sub(r"[^A-Z0-9]", "", (raw or "").upper())


class Event(models.Model):
    representative = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="hosted_events"
    )
    directory_entry = models.ForeignKey(
        "chat.Corporate_DB", null=True, blank=True, on_delete=models.SET_NULL, related_name="events"
    )
    # Organization names don't have to be unique; the code does.
    code = models.CharField("organization code", max_length=12, unique=True, editable=False)
    company_name = models.CharField("organization name", max_length=200)
    department = models.CharField(max_length=200, blank=True)
    title = models.CharField(max_length=150, default="Secret Santa")
    expected_count = models.PositiveIntegerField(null=True, blank=True,
                                                 help_text="Optional: number of employees expected to join")
    budget = models.CharField(max_length=40, blank=True)
    exchange_date = models.DateField(null=True, blank=True)
    note = models.TextField(blank=True)
    drawn_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.code:
            code = new_org_code()
            while Event.objects.filter(code=code).exists():
                code = new_org_code()
            self.code = code
        super().save(*args, **kwargs)

    @property
    def display_code(self):
        """ABCD-EFGH: easier to read out than one long block."""
        return f"{self.code[:4]}-{self.code[4:]}" if len(self.code) == 8 else self.code

    @property
    def is_drawn(self):
        return self.drawn_at is not None

    def get_absolute_url(self):
        return reverse("event_detail", args=[self.pk])

    def __str__(self):
        return f"{self.representative} - {self.company_name} / {self.department}"


class AffiliateSettings(models.Model):
    """Site-wide Amazon affiliate settings, edited in Django admin (one row only).

    When it's switched on, a Secret Santa who has unwrapped their giftee sees
    "Find on Amazon" links for each wishlist item, plus a "Browse gifts" button.
    """

    enabled = models.BooleanField("show Amazon gift links", default=False)
    store_domain = models.CharField(
        max_length=60, default="www.amazon.in",
        help_text="Amazon store to send people to, e.g. www.amazon.in or www.amazon.com",
    )
    affiliate_tag = models.CharField(
        max_length=60, blank=True,
        help_text="Your Amazon Associates tracking ID, e.g. yourname-21. Added to every Amazon link as ?tag=…",
    )
    browse_link = models.URLField(
        max_length=500, blank=True,
        help_text="Optional: your own affiliate link for the 'Browse gifts' button (for example an "
                  "Amazon gift-ideas page or storefront). Left blank, it searches Amazon for gifts.",
    )
    disclosure = models.CharField(
        max_length=200, default="As an Amazon Associate we earn from qualifying purchases.",
        help_text="Shown under the links. Amazon requires an affiliate disclosure.",
    )

    class Meta:
        verbose_name = "Amazon affiliate settings"
        verbose_name_plural = "Amazon affiliate settings"

    def __str__(self):
        return "Amazon affiliate settings"

    @classmethod
    def load(cls):
        return cls.objects.order_by("pk").first() or cls()

    @property
    def active(self):
        return self.enabled and bool(self.affiliate_tag or self.browse_link)

    def _domain(self):
        d = re.sub(r"^https?://", "", self.store_domain.strip()).strip("/")
        return d or "www.amazon.in"

    def search_url(self, query):
        from urllib.parse import urlencode

        params = {"k": query}
        if self.affiliate_tag:
            params["tag"] = self.affiliate_tag.strip()
        return f"https://{self._domain()}/s?{urlencode(params)}"

    def browse_url(self, budget=""):
        if self.browse_link:
            return self.browse_link
        amount = re.sub(r"\D", "", budget or "")
        return self.search_url(f"secret santa gifts under {amount}" if amount else "secret santa gifts")

    def links_for(self, member):
        """Shopping links for one Secret Santa: one per wishlist item of their giftee,
        plus the browse button. Empty when switched off."""
        if not self.active or member.giftee is None:
            return None
        items = [s.strip(" -•*\t") for s in re.split(r"[\n,;]+", member.giftee.wishlist or "")]
        items = [s[:80] for s in items if len(s) > 1][:8]
        return {
            "items": [{"label": s, "url": self.search_url(s)} for s in items],
            "browse": self.browse_url(member.event.budget),
            "disclosure": self.disclosure,
        }


class EventMember(models.Model):
    """An employee taking part in one event (replaces the old `event_member`)."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    wishlist = models.TextField(blank=True)
    giftee = models.OneToOneField(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="secret_santa"
    )
    has_revealed = models.BooleanField(default=False)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["user__first_name", "user__email"]
        constraints = [
            models.UniqueConstraint(fields=["event", "user"], name="one_membership_per_event"),
        ]

    @property
    def display_name(self):
        return self.user.display_name

    def get_absolute_url(self):
        return reverse("member_page", args=[self.event_id])

    def __str__(self):
        return f"{self.user.username}"
