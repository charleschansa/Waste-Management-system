# Waste Management System - Sprint 1

This repository contains a minimal Django project scaffold for the Waste Management System.

Quick start (development):

1. Create a virtual environment and activate it.
2. Install requirements: pip install -r requirements.txt
3. Run migrations: python manage.py migrate
4. Create superuser: python manage.py createsuperuser
5. Start dev server: python manage.py runserver

Notes: The project uses SQLite in development by default. A MySQL configuration template is included in `waste_management_system/settings_mysql.py`.

## Email configuration

Transactional emails (request confirmations, status updates) use Django's email backend. By default, the project falls back to the console backend in debug mode so messages appear in the terminal. To send real emails, configure either Mailgun (recommended for production) or your preferred SMTP provider via environment variables before starting the server.

### Mailgun (auto-detected)

If you supply Mailgun credentials the project automatically switches to Mailgun's SMTP servers. Replace the sandbox domain with your own production domain if applicable.

```
# PowerShell
$env:MAILGUN_SMTP_LOGIN='postmaster@sandbox123456.mailgun.org'
$env:MAILGUN_SMTP_PASSWORD='your_mailgun_smtp_password'
$env:MAILGUN_SMTP_SERVER='smtp.mailgun.org'
$env:MAILGUN_SMTP_PORT='587'
$env:MAILGUN_FROM_EMAIL='Waste Management System <postmaster@sandbox123456.mailgun.org>'

# Command Prompt
set MAILGUN_SMTP_LOGIN=postmaster@sandbox123456.mailgun.org
set MAILGUN_SMTP_PASSWORD=your_mailgun_smtp_password
set MAILGUN_SMTP_SERVER=smtp.mailgun.org
set MAILGUN_SMTP_PORT=587
set MAILGUN_FROM_EMAIL="Waste Management System <postmaster@sandbox123456.mailgun.org>"
```

The Mailgun SMTP password is available in the Mailgun dashboard under **Sending > Domain Settings > SMTP Credentials**. Consider adding these entries to a `.env` file or your hosting provider's secret manager instead of exporting them manually.

### Gmail or other SMTP providers

If you would rather use Gmail (or any other SMTP server), export the standard Django variables instead. Example Gmail configuration:

```
# PowerShell
$env:DJANGO_EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend'
$env:DJANGO_EMAIL_HOST='smtp.gmail.com'
$env:DJANGO_EMAIL_PORT='587'
$env:DJANGO_EMAIL_HOST_USER='your_account@gmail.com'
$env:DJANGO_EMAIL_HOST_PASSWORD='your_app_password'
$env:DJANGO_EMAIL_USE_TLS='1'
$env:DJANGO_DEFAULT_FROM_EMAIL='your_account@gmail.com'

# Command Prompt
set DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
set DJANGO_EMAIL_HOST=smtp.gmail.com
set DJANGO_EMAIL_PORT=587
set DJANGO_EMAIL_HOST_USER=your_account@gmail.com
set DJANGO_EMAIL_HOST_PASSWORD=your_app_password
set DJANGO_EMAIL_USE_TLS=1
set DJANGO_DEFAULT_FROM_EMAIL=your_account@gmail.com
```

For Gmail you must enable 2-Step Verification and generate an App Password to use in place of your normal account password. Adjust the host, username, or port values as needed for other providers. Once these environment variables are present the application delivers mail to each logged-in user's registered email address instead of printing messages to the console.
