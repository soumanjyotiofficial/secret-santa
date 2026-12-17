import json
import random
import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from chat.models import ChatMessage

from .models import AffiliateSettings, Event, EventMember
from .services import DrawError, make_assignments

User = get_user_model()
PW = "Snowy-Reindeer-2026"


class DrawTests(TestCase):
    def test_every_person_gives_and_receives_once(self):
        for seed in range(200):
            people = list(range(10))
            pairs = make_assignments(people, rng=random.Random(seed))
            self.assertEqual(sorted(pairs.values()), people)
            self.assertTrue(all(g != r for g, r in pairs.items()))

    def test_one_single_circle(self):
        """Following giver → giftee from anyone visits everybody once, then comes back."""
        for seed in range(50):
            pairs = make_assignments(list(range(9)), rng=random.Random(seed))
            seen, cur = [], 0
            while cur not in seen:
                seen.append(cur)
                cur = pairs[cur]
            self.assertEqual(len(seen), 9)
            self.assertEqual(cur, 0)

    def test_needs_three(self):
        with self.assertRaises(DrawError):
            make_assignments([1, 2])


class OrganizationFlowTests(TestCase):
    def setUp(self):
        r = self.client.post(reverse("registration"), {
            "first_name": "Riya", "last_name": "Host", "username": "riya", "email": "riya@novatech.com",
            "phone": "9999999999", "password": PW, "password2": PW,
        })
        # Representative goes straight to registering the organization.
        self.assertRedirects(r, reverse("event_create"))
        self.rep = User.objects.get(username="riya")

    def register_org(self, name="NovaTech Solutions", join_myself=False, client=None, **extra):
        data = {"company": name, "title": "Secret Santa 2026", "budget": "₹1,000", **extra}
        if join_myself:
            data["join_myself"] = "on"
        (client or self.client).post(reverse("event_create"), data)
        return Event.objects.order_by("-pk").first()

    def signup(self, code, n, **extra):
        c = self.client_class()
        r = c.post(reverse("join_organization"), {
            "code": code, "first_name": f"Emp{n}", "last_name": "Person", "email": f"emp{n}@novatech.com",
            "phone": "98765 43210", "password": PW, "password2": PW, **extra,
        })
        return c, r

    def org_with_members(self, n=4, **kw):
        event = self.register_org(**kw)
        clients = {}
        for i in range(n):
            c, r = self.signup(event.code, i)
            self.assertRedirects(r, reverse("member_page", args=[event.pk]))
            clients[f"emp{i}@novatech.com"] = c
        return event, clients

    # ----- organization + code -----

    def test_register_org_gives_unique_code_names_can_repeat(self):
        a = self.register_org("Globex")
        b = self.register_org("Globex")
        self.assertEqual(Event.objects.filter(company_name="Globex").count(), 2)
        self.assertNotEqual(a.code, b.code)
        self.assertRegex(a.code, r"^[A-Z0-9]{8}$")
        page = self.client.get(a.get_absolute_url())
        self.assertContains(page, a.display_code)
        self.assertContains(page, "Assign Secret Santa")

    def test_representative_can_take_part(self):
        event = self.register_org(join_myself=True)
        self.assertTrue(EventMember.objects.filter(event=event, user=self.rep).exists())

    def test_employees_cannot_register_organizations(self):
        event = self.register_org()
        emp, _ = self.signup(event.code, 0)
        self.assertRedirects(emp.get(reverse("event_create")), reverse("my_santa"))

    # ----- employee sign up -----

    def test_signup_with_code_any_case_and_dash(self):
        event = self.register_org()
        typed = f"{event.code[:4].lower()}-{event.code[4:].lower()}"
        c, r = self.signup(typed, 0)
        self.assertRedirects(r, reverse("member_page", args=[event.pk]))
        user = User.objects.get(email="emp0@novatech.com")
        self.assertFalse(user.is_representative)
        self.assertEqual(user.phone_number, "9876543210")
        self.assertTrue(EventMember.objects.filter(event=event, user=user).exists())

    def test_wrong_code_and_existing_email(self):
        event = self.register_org()
        _, r = self.signup("NOPE1234", 0)
        self.assertContains(r, "doesn&#x27;t match any organization")
        self.assertFalse(User.objects.filter(email="emp0@novatech.com").exists())
        self.signup(event.code, 0)
        _, r = self.signup(event.code, 0)
        self.assertContains(r, "already exists")

    def test_logged_in_user_joins_with_code(self):
        first = self.register_org("First")
        second = self.register_org("Second")
        c, _ = self.signup(first.code, 0)
        r = c.post(reverse("join_organization"), {"code": second.code})
        self.assertRedirects(r, reverse("member_page", args=[second.pk]))
        self.assertEqual(EventMember.objects.filter(user__email="emp0@novatech.com").count(), 2)

    def test_join_link_prefills_code(self):
        event = self.register_org()
        r = self.client_class().get(reverse("join_organization") + f"?code={event.code}")
        self.assertContains(r, f'value="{event.code}"')

    # ----- assigning -----

    def test_assign_makes_one_circle_and_closes_signups(self):
        event, _ = self.org_with_members(6)
        mail.outbox.clear()
        self.client.post(reverse("event_draw", args=[event.pk]))
        event.refresh_from_db()
        self.assertTrue(event.is_drawn)
        members = {m.pk: m for m in event.members.all()}
        self.assertEqual(sorted(m.giftee_id for m in members.values()), sorted(members))  # one Santa each
        start = cur = next(iter(members))
        steps = 0
        while True:
            cur = members[cur].giftee_id
            steps += 1
            if cur == start:
                break
        self.assertEqual(steps, 6)  # a single circle through everyone
        self.assertEqual(len(mail.outbox), 6)

        _, r = self.signup(event.code, 99)
        self.assertContains(r, "already been assigned")
        self.assertFalse(User.objects.filter(email="emp99@novatech.com").exists())

        self.client.post(reverse("event_reset", args=[event.pk]))
        _, r = self.signup(event.code, 99)
        self.assertRedirects(r, reverse("member_page", args=[event.pk]))

    def test_needs_three_members(self):
        event, _ = self.org_with_members(2)
        self.client.post(reverse("event_draw", args=[event.pk]))
        event.refresh_from_db()
        self.assertFalse(event.is_drawn)

    def test_reset_clears_assignment_and_chats(self):
        event, _ = self.org_with_members(3)
        self.client.post(reverse("event_draw", args=[event.pk]))
        ChatMessage.objects.create(santa=event.members.first(), from_santa=True, text="hi")
        self.client.post(reverse("event_reset", args=[event.pk]))
        event.refresh_from_db()
        self.assertFalse(event.is_drawn)
        self.assertFalse(ChatMessage.objects.exists())
        self.assertFalse(event.members.exclude(giftee=None).exists())

    def test_no_add_by_hand_on_org_page(self):
        event = self.register_org()
        page = self.client.get(event.get_absolute_url())
        self.assertNotContains(page, 'name="m_email"')
        self.assertNotContains(page, "Email the invite again")

    # ----- privacy: nobody sees anyone else's Secret Santa -----

    def test_representative_cannot_see_assignments(self):
        event, _ = self.org_with_members(4)
        self.client.post(reverse("event_draw", args=[event.pk]))
        page = self.client.get(event.get_absolute_url()).content.decode()
        self.assertNotIn("You're gifting", page)
        self.assertNotIn("Secret Santa for <b>", page)
        # The rep isn't a member, so has no Secret Santa page, reveal or chat of their own.
        self.assertEqual(self.client.get(reverse("member_page", args=[event.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("member_reveal", args=[event.pk])).status_code, 404)
        for role in ("giftee", "santa"):
            self.assertEqual(self.client.get(reverse("chat_thread", args=[event.pk, role])).status_code, 404)

    def test_representative_taking_part_sees_only_own_giftee(self):
        event, _ = self.org_with_members(3, join_myself=True)
        self.client.post(reverse("event_draw", args=[event.pk]))
        me = EventMember.objects.get(event=event, user=self.rep)
        res = self.client.post(reverse("member_reveal", args=[event.pk])).json()
        self.assertEqual(res["name"], me.giftee.display_name)
        others = event.members.exclude(pk__in=[me.pk, me.giftee_id])
        page = self.client.get(event.get_absolute_url()).content.decode()
        self.assertNotIn("You're gifting", page)
        self.assertNotIn("Secret Santa for <b>", page)
        self.assertEqual(set(res), {"name", "wishlist", "department", "shop"})
        self.assertTrue(others.exists())

    def test_employee_sees_only_own_giftee_and_never_own_santa(self):
        event, clients = self.org_with_members(5)
        self.client.post(reverse("event_draw", args=[event.pk]))
        alice = clients["emp0@novatech.com"]
        me = EventMember.objects.get(event=event, user__email="emp0@novatech.com")
        my_santa = EventMember.objects.get(giftee=me)

        page = alice.get(reverse("member_page", args=[event.pk])).content.decode()
        self.assertNotIn(me.giftee.display_name, page)  # hidden until unwrapped
        self.assertNotIn(my_santa.display_name, page)
        res = alice.post(reverse("member_reveal", args=[event.pk])).json()
        self.assertEqual(res["name"], me.giftee.display_name)
        page = alice.get(reverse("member_page", args=[event.pk])).content.decode()
        if my_santa.pk != me.giftee_id:
            self.assertNotIn(my_santa.display_name, page)
        listing = alice.get(reverse("my_santa")).content.decode()
        self.assertIn(me.giftee.display_name, listing)
        for other in event.members.exclude(pk__in=[me.pk, me.giftee_id]):
            self.assertNotIn(other.display_name, page)
            self.assertNotIn(other.display_name, listing)

        # No access to the organization page or anyone else's controls.
        self.assertEqual(alice.get(event.get_absolute_url()).status_code, 404)
        self.assertEqual(alice.post(reverse("event_draw", args=[event.pk])).status_code, 404)
        self.assertEqual(alice.post(reverse("event_reset", args=[event.pk])).status_code, 404)

    def test_outsider_sees_nothing(self):
        event, _ = self.org_with_members(3)
        self.client.post(reverse("event_draw", args=[event.pk]))
        outsider = self.client_class()
        User.objects.create_user("out", "out@x.com", PW)
        outsider.login(username="out", password=PW)
        for url in (reverse("member_page", args=[event.pk]), event.get_absolute_url(),
                    reverse("chat_thread", args=[event.pk, "giftee"])):
            self.assertEqual(outsider.get(url).status_code, 404, url)
        self.assertEqual(outsider.post(reverse("member_reveal", args=[event.pk])).status_code, 404)

    def test_chat_stays_anonymous(self):
        event, clients = self.org_with_members(4)
        self.client.post(reverse("event_draw", args=[event.pk]))
        alice = clients["emp0@novatech.com"]
        me = EventMember.objects.get(event=event, user__email="emp0@novatech.com")
        url = reverse("chat_thread", args=[event.pk, "giftee"])
        self.assertEqual(alice.get(url).status_code, 404)  # locked until unwrapped
        alice.post(reverse("member_reveal", args=[event.pk]))
        alice.post(url, json.dumps({"text": "Favourite colour?"}), content_type="application/json")
        giftee = clients[me.giftee.user.email]
        thread = giftee.get(reverse("chat_thread", args=[event.pk, "santa"])).json()["messages"]
        self.assertEqual([m["text"] for m in thread], ["Favourite colour?"])
        self.assertNotIn("Emp0", json.dumps(thread))
        self.assertNotIn("emp0", json.dumps(thread))

    def test_admin_does_not_show_pairs(self):
        event, _ = self.org_with_members(3)
        self.client.post(reverse("event_draw", args=[event.pk]))
        admin = self.client_class()
        User.objects.create_superuser("boss", "boss@x.com", PW)
        admin.login(username="boss", password=PW)
        m = event.members.first()
        page = admin.get(reverse("admin:events_eventmember_change", args=[m.pk])).content.decode()
        self.assertNotIn("giftee", page)
        self.assertNotIn(m.giftee.user.email, page)
        r = admin.get(reverse("admin:events_eventmember_changelist") + f"?giftee__id__exact={m.giftee_id}")
        self.assertNotEqual(r.status_code, 200)  # can't filter by giftee either

    def test_admin_can_add_member_but_not_after_assigning(self):
        event, _ = self.org_with_members(3)
        admin = self.client_class()
        User.objects.create_superuser("boss", "boss@x.com", PW)
        admin.login(username="boss", password=PW)
        add_url = reverse("admin:events_eventmember_add")
        page = admin.get(add_url).content.decode()
        self.assertNotIn("giftee", page)
        newbie = User.objects.create_user("newbie", "newbie@x.com", PW)

        r = admin.post(add_url, {"event": event.pk, "user": newbie.pk, "wishlist": "Socks"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(EventMember.objects.filter(event=event, user=newbie, wishlist="Socks").exists())

        r = admin.post(add_url, {"event": event.pk, "user": newbie.pk})  # already a member
        self.assertEqual(r.status_code, 200)
        self.assertEqual(EventMember.objects.filter(event=event, user=newbie).count(), 1)

        self.client.post(reverse("event_draw", args=[event.pk]))
        late = User.objects.create_user("late", "late@x.com", PW)
        r = admin.post(add_url, {"event": event.pk, "user": late.pk})
        self.assertContains(r, "already assigned")
        self.assertFalse(EventMember.objects.filter(user=late).exists())

        # Existing members stay read-only.
        m = EventMember.objects.get(event=event, user=newbie)
        r = admin.post(reverse("admin:events_eventmember_change", args=[m.pk]), {"wishlist": "x"})
        self.assertEqual(r.status_code, 403)

    def test_admin_can_live_at_a_secret_path(self):
        from importlib import reload

        from django.test import override_settings
        from django.urls import clear_url_caches

        import secret_santa.urls as root_urls

        try:
            with override_settings(ADMIN_URL="hidden-panel-x7q/"):
                clear_url_caches()
                reload(root_urls)
                self.assertEqual(self.client.get("/admin/").status_code, 404)
                self.assertEqual(self.client.get("/admin/login/").status_code, 404)
                self.assertEqual(self.client.get("/hidden-panel-x7q/login/").status_code, 200)
        finally:
            clear_url_caches()
            reload(root_urls)
        self.assertEqual(self.client.get("/admin/login/").status_code, 200)

    # ----- Amazon affiliate links -----

    def test_amazon_links_only_when_enabled_and_after_unwrapping(self):
        event, clients = self.org_with_members(3)
        self.client.post(reverse("event_draw", args=[event.pk]))
        alice = clients["emp0@novatech.com"]
        me = EventMember.objects.get(event=event, user__email="emp0@novatech.com")
        me.giftee.wishlist = "Filter coffee\nBoard games, cosy scarf"
        me.giftee.save()

        res = alice.post(reverse("member_reveal", args=[event.pk])).json()
        self.assertIsNone(res["shop"])  # switched off by default
        self.assertNotContains(alice.get(reverse("member_page", args=[event.pk])), "amazon.")

        AffiliateSettings.objects.create(enabled=True, affiliate_tag="mytag-21", store_domain="www.amazon.in")
        res = alice.post(reverse("member_reveal", args=[event.pk])).json()
        self.assertEqual([i["label"] for i in res["shop"]["items"]], ["Filter coffee", "Board games", "cosy scarf"])
        self.assertEqual(res["shop"]["items"][0]["url"],
                         "https://www.amazon.in/s?k=Filter+coffee&tag=mytag-21")
        self.assertIn("tag=mytag-21", res["shop"]["browse"])
        self.assertIn("under+1000", res["shop"]["browse"])
        page = alice.get(reverse("member_page", args=[event.pk]))
        self.assertContains(page, "tag=mytag-21")
        self.assertContains(page, 'rel="sponsored noopener noreferrer"')
        self.assertContains(page, "Amazon Associate")

    def test_custom_browse_link(self):
        s = AffiliateSettings(enabled=True, browse_link="https://amzn.to/abc123")
        self.assertTrue(s.active)
        self.assertEqual(s.browse_url("₹500"), "https://amzn.to/abc123")
        self.assertFalse(AffiliateSettings(enabled=True).active)  # needs a tag or a link

    def test_purchase_gifts_page(self):
        anon = self.client_class().get(reverse("purchase_gifts"))
        self.assertContains(anon, "Gift ideas")
        self.assertContains(anon, "amazon.in/s?k=")
        self.assertNotContains(anon, "tag=")

        event, clients = self.org_with_members(4)
        self.client.post(reverse("event_draw", args=[event.pk]))
        AffiliateSettings.objects.create(enabled=True, affiliate_tag="mytag-21")
        alice = clients["emp0@novatech.com"]
        me = EventMember.objects.get(event=event, user__email="emp0@novatech.com")
        me.giftee.wishlist = "Filter coffee"
        me.giftee.save()

        page = alice.get(reverse("purchase_gifts")).content.decode()
        self.assertNotIn("For your giftee", page)  # not unwrapped yet: no spoilers
        self.assertNotIn(me.giftee.display_name, page)
        self.assertIn("tag=mytag-21", page)
        self.assertIn("Amazon Associate", page)

        alice.post(reverse("member_reveal", args=[event.pk]))
        page = alice.get(reverse("purchase_gifts")).content.decode()
        self.assertIn(me.giftee.display_name, page)
        self.assertIn("k=Filter+coffee&amp;tag=mytag-21", page)
        for other in event.members.exclude(pk__in=[me.pk, me.giftee_id]):
            self.assertNotIn(other.display_name, page)
        # The representative (not a member) gets ideas only, no one's pairing.
        rep_page = self.client.get(reverse("purchase_gifts")).content.decode()
        self.assertNotIn("For your giftee", rep_page)

    # ----- pages -----

    def test_pages_render(self):
        event, _ = self.org_with_members(3)
        for name, args in [("home", []), ("view_corprate_database", []), ("event_create", []), ("my_events", []),
                           ("event_detail", [event.pk]), ("my_santa", []), ("my_profile", []),
                           ("join_organization", [])]:
            self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 200, name)
        self.client.logout()
        for name in ("home", "login_page", "registration", "view_corprate_database", "join_organization"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_login_redirects_by_role(self):
        self.client.logout()
        r = self.client.post(reverse("login_page"), {"username": "riya", "password": PW})
        self.assertRedirects(r, reverse("my_events"))
