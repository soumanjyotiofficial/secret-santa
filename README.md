# 🎅 Corporate Secret Santa Platform

Django 6 project. A department representative registers, creates a Secret Santa event for
their company + department, uploads the employee list, and draws names. Employees get an
invite, set a password, unwrap an animated gift box to see who they're gifting, and chat
anonymously with their giftee and their own Secret Santa.

## Run it
From the `Secret_Santa` folder:

Windows
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
cd secret_santa
python manage.py migrate
python manage.py runserver
```
macOS / Linux: same, but `python3 -m venv venv` and `source venv/bin/activate`.

Open http://127.0.0.1:8000

`migrate` adds the new tables to your existing `db.sqlite3`. Your users and the 92 directory
rows stay as they are.

## How it works
1. **Representative signs up**: `/register-your-company-for-secret-santa-this-cristmas/`.
   Accounts made here are flagged `is_representative`. Sign-up forms ask for a personal email, not a work email.
2. **Register the organization**: right after signing up, the representative lands on
   `/register-your-organization/`, enters the organization name (it doesn't have to be unique)
   and optionally the department, budget and date, and gets a unique **organization code** such as `3EYS-MNTT`.
   The organization page has *Copy code* and *Copy sign-up link* buttons.
3. **Employees sign up with the code** at `/join/` (or `/join/?code=…`). Codes are accepted in any case,
   with or without the dash. Someone who already has an account logs in and enters the code on *My Secret Santa*.
   The representative can still add someone by hand, and that person gets an email invite.
4. **Assign Secret Santa**: once everyone has joined, the representative presses the button. Members are put
   in one circle in random order, and each person is Secret Santa for the next, so everyone gives one gift
   and has exactly one Secret Santa. After that the code is closed to new sign-ups until the assignment is reset.
5. **Privacy**: each person sees only their own giftee. Nobody sees who their own Secret Santa is, and nobody,
   including the representative and Django admins, can see anyone else's pairing. Admin can't filter by giftee,
   can't read chat text, and can't edit assignments.
6. **Employees**: log in at `/login-to-send-wish-to-your-secret-santa/` with email or username, open
   *My Secret Santa*, tap the gift to unwrap, add a wishlist, and chat:
   - **Chat with your giftee**: you appear only as "Secret Santa".
   - **Message your Secret Santa**: send wishes; their name stays hidden.
7. **Amazon affiliate links**: in Django admin → Events → *Amazon affiliate settings*, add the one settings row:
   tick *Show Amazon gift links*, set the store (default `www.amazon.in`) and your Associates tracking ID
   (e.g. `yourname-21`). You can also paste your own affiliate link for the *Browse gifts* button.
   After someone unwraps their giftee, they see a *Find on Amazon* link for each wishlist item and a
   *Browse gifts on Amazon* button, all carrying your tag, plus the affiliate disclosure Amazon requires.
8. **Company directory**: `/secret-santa-check-my-company/`. Search by company or department.
   Admins can bulk import `compay_db.csv` in Django admin → Chat → Corporate_DB → Import.

## Email
Emails print in the terminal by default. For real email, set the SMTP lines in `secret_santa/settings.py`.

## Tests
`python manage.py test events`

## What changed from the original project
- New `events` app with `Event` and `EventMember`. These used to sit in `secret_santa/models.py`,
  outside any app, so Django never created their tables. The field `user_` became `user` because Django rejects field names ending in `_`.
- `chat` app: `ChatMessage` model plus a JSON chat API (the page checks for new messages every 4 seconds).
- Login now accepts email **or** username. Previously it asked for a username while
  accounts log in by email, so it always failed.
- `Account/views.py` imported apps from another project (tournament, wallet) and would crash.
  It now has a working profile page (`/account/`). The unused `share_views.py` and `share_function.py` were removed.
- `django_ckeditor_5` was removed from `INSTALLED_APPS` because nothing used it. If you need it again, add it back and `pip install django-ckeditor-5`.
- The stray `secret_santa/__init__.py` next to `manage.py` was removed because it broke `manage.py test`.
- Tailwind was replaced by a custom Christmas theme in `static/css/style.css` and `static/js/main.js`:
  string lights, falling snow, a flying sleigh, a twinkling tree, a shake-the-hat draw, a gift-box reveal with confetti, and snowy hills.
  Animations switch off when the user has "reduce motion" turned on.
- The made-up client testimonials on the home page were replaced with a features section.
- Existing accounts made before this change aren't flagged as representatives. Superusers can still create events.
  To allow another existing user, tick *Is representative* in admin.
