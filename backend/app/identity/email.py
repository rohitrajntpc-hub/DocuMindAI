import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import urlencode

from app.settings import Settings


def deliver(config: Settings, recipient: str, purpose: str, token: str) -> None:
    path = "verify-email" if purpose == "verify" else "reset-password"
    url = f"{config.public_web_url.rstrip('/')}/{path}#{urlencode({'token': token})}"
    message = EmailMessage()
    message["From"] = config.smtp_sender
    message["To"] = recipient
    message["Subject"] = (
        "Verify your DocuMind email" if purpose == "verify" else "Reset your password"
    )
    message.set_content(
        f"Open this link to continue:\n{url}\n\nIgnore this if you did not request it."
    )
    send_message(config, message)


def send_message(config: Settings, message: EmailMessage) -> None:
    with smtplib.SMTP(config.smtp_host, config.smtp_port, timeout=8) as smtp:
        if config.smtp_starttls:
            smtp.starttls(context=ssl.create_default_context())
        if config.smtp_username:
            if not config.smtp_starttls:
                raise smtplib.SMTPException("Authenticated relay requires STARTTLS")
            smtp.login(config.smtp_username, config.smtp_password.get_secret_value())
        smtp.send_message(message)
