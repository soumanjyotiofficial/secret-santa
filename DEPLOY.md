# Put Secret Santa online for free (PythonAnywhere)

PythonAnywhere's free "Beginner" account runs a Django site at `https://YOURNAME.pythonanywhere.com`
and keeps the SQLite database between restarts. Things to know about the free plan:

- The site **stops after 1 month** unless you log in and click **"Run until 1 month from today"** on the Web tab.
  You'll get an email reminder before it expires.
- 512 MB of disk and a daily CPU allowance: plenty for an office Secret Santa.
- Outgoing internet is limited, so **emails may not send** on a free account. The app works fine without
  email: people sign up with the organization code and see everything on the site.
- Amazon links work normally, because they open in the visitor's own browser.

In the steps below, replace `YOURNAME` with your PythonAnywhere username.

## 1. Create the account
Sign up for a free **Beginner** account at https://www.pythonanywhere.com. Your username becomes
part of the web address, so pick it with that in mind.

## 2. Get the code from GitHub
The code is in the private repository `soumanjyotiofficial/secret-santa`. A private repository needs
a token to download:

1. On GitHub: profile picture → **Settings → Developer settings → Personal access tokens →
   Fine-grained tokens → Generate new token**. Give it access to **only** `secret-santa`, with
   **Contents: Read-only**. Copy the token (it's shown once).
2. On PythonAnywhere open **Consoles → Bash** and run:

```bash
git clone https://github.com/soumanjyotiofficial/secret-santa.git Secret_Santa
```

   When it asks, the username is `soumanjyotiofficial` and the password is the **token**, not your
   GitHub password.

**Your database isn't on GitHub** (it holds people's emails and password hashes, so it's kept out on purpose).
To bring your existing data across, upload `secret_santa/db.sqlite3` from your computer on the
**Files** tab into `/home/YOURNAME/Secret_Santa/secret_santa/`. Skip that to start with an empty site.

(No GitHub? Upload `secret_santa_upload.zip` on the **Files** tab and run `unzip secret_santa_upload.zip`
instead of `git clone`.)

## 3. Install it (Bash console)
In the same Bash console, run these one at a time:

```bash
cd Secret_Santa
python3.13 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cd secret_santa
python manage.py migrate
python manage.py collectstatic --noinput
```

If `python3.13` isn't found, try `python3.12`. Django 6 needs Python 3.12 or newer. If neither exists,
go to **Account → System image** and switch to the newest image.

If you didn't upload your existing database, also run `python manage.py createsuperuser`
to make an admin login.

Make a secret key and keep it for step 4:

```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

## 4. Create the web app (Web tab)
1. **Add a new web app** → Next → **Manual configuration** (not "Django") → **Python 3.13**
   (the same version as in step 3) → Next.
2. **Virtualenv**: enter `/home/YOURNAME/Secret_Santa/venv`
3. **Source code** and **Working directory**: `/home/YOURNAME/Secret_Santa/secret_santa`
4. **Static files**: add URL `/static/` with directory `/home/YOURNAME/Secret_Santa/secret_santa/staticfiles`
5. **Security**: turn on **Force HTTPS**.
6. Click the **WSGI configuration file** link, delete everything in it, paste this, fill in your
   username and secret key, and **Save**:

```python
import os
import sys

path = "/home/YOURNAME/Secret_Santa/secret_santa"
if path not in sys.path:
    sys.path.insert(0, path)

os.environ["DJANGO_SETTINGS_MODULE"] = "secret_santa.settings"
os.environ["DJANGO_DEBUG"] = "0"
os.environ["DJANGO_SECRET_KEY"] = "PASTE-THE-SECRET-KEY-HERE"
os.environ["DJANGO_ALLOWED_HOSTS"] = "YOURNAME.pythonanywhere.com"

from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
```

7. Scroll up and click the big green **Reload** button.
8. Open `https://YOURNAME.pythonanywhere.com`. The admin is at `/admin/`.

## 5. After it's live
- **Amazon affiliate links**: in `/admin/` → Amazon affiliate settings, add your tracking ID.
- **Every month**: Web tab → **Run until 1 month from today**.
- **Something broke?** Web tab → **Error log** shows what went wrong.

## Updating the site later
Push your changes to GitHub from your computer, then in a PythonAnywhere Bash console:

```bash
cd ~/Secret_Santa && git pull
source venv/bin/activate && pip install -r requirements.txt
cd secret_santa
python manage.py migrate
python manage.py collectstatic --noinput
```

and click **Reload** on the Web tab.
