# Deploy on PythonAnywhere Free

This guide is for a portfolio demo, not production. PythonAnywhere's current free-account limits include one web app that expires after one month, 512 MiB of disk, one worker, and restricted outbound network access. SQLite is available. Check the provider's current limits before deploying.

## 1. Upload the source

Download the repository as a ZIP from GitHub, then upload and extract it in PythonAnywhere's Files page. The project folder should contain `manage.py` and `requirements.txt`.

## 2. Create the virtual environment

In a Bash console, use Python 3.13:

```bash
cd ~/inventory-orders-api
mkvirtualenv --python=/usr/bin/python3.13 inventory-api
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py collectstatic --noinput
```

If the account uses a different home folder or system image, use the Python 3.13 executable shown in its account documentation.

## 3. Create the web app

From the Web tab, add a web app using Manual Configuration and Python 3.13. Set the virtualenv to `/home/YOUR_USERNAME/.virtualenvs/inventory-api`.

Edit the WSGI file linked from the Web tab. Replace its contents with this, changing the two username values and setting a unique secret key:

```python
import os
import sys

project_path = "/home/YOUR_USERNAME/inventory-orders-api"
if project_path not in sys.path:
    sys.path.insert(0, project_path)

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
os.environ["SECRET_KEY"] = "PASTE_A_PRIVATE_RANDOM_SECRET_HERE"
os.environ["DEBUG"] = "false"
os.environ["ALLOWED_HOSTS"] = "YOUR_USERNAME.pythonanywhere.com"

from django.core.wsgi import get_wsgi_application

application = get_wsgi_application()
```

Generate the secret in a Bash console with:

```bash
python -c 'import secrets; print(secrets.token_urlsafe(48))'
```

Keep the generated key in the private WSGI configuration; do not commit it to GitHub.

## 4. Configure static files and reload

In the Web tab, add a static file mapping:

- URL: `/static/`
- Directory: `/home/YOUR_USERNAME/inventory-orders-api/staticfiles`

Save the configuration and reload the web app. Open `https://YOUR_USERNAME.pythonanywhere.com/api/health/`, then `/api/v1/products/` and `/api/docs/` to check the demo.

The demo database is a small SQLite file under the uploaded project directory. The sample catalog is fictional, the customer/order endpoints require staff authentication, and this public demo is not for real customer records.
