import smtplib
from email.message import EmailMessage

from app.config import settings


def send_mail(to: str, subject: str, text: str) -> None:
    """Sends one email with the standard library of Python. It blocks, so call it with asyncio.to_thread."""
    mail = EmailMessage()
    mail["From"] = "hello@shopnest.example"
    mail["To"] = to
    mail["Subject"] = subject
    mail.set_content(text)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=5) as server:
        server.send_message(mail)
