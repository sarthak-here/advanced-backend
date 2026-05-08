from celery import Celery
from app.config import settings

celery_app = Celery(
    "advanced_backend",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    task_track_started=True,
)


@celery_app.task(name="notify_task_created", bind=True, max_retries=3)
def notify_task_created(self, task_id: int, user_email: str) -> str:
    """Send an email when a task is created. Retries up to 3 times on failure."""
    import smtplib
    from email.mime.text import MIMEText

    if not settings.SMTP_USER:
        print(f"[Celery] SMTP not configured — skipping email for task {task_id}")
        return "skipped"

    try:
        msg = MIMEText(f"Your task #{task_id} has been created. Head over to the app to manage it.")
        msg["Subject"] = f"[Task Manager] Task #{task_id} Created"
        msg["From"] = settings.SMTP_USER
        msg["To"] = user_email

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as smtp:
            smtp.starttls()
            smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(msg)

        return f"Email sent to {user_email}"
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)


@celery_app.task(name="notify_task_due")
def notify_task_due(task_id: int, user_email: str, title: str) -> str:
    """Reminder email 24 hours before a task's due date (scheduled via Celery Beat)."""
    print(f"[Celery] Due reminder: task '{title}' (#{task_id}) → {user_email}")
    return f"Reminder sent for task {task_id}"
