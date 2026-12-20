import smtplib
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
    with smtplib.SMTP(config.smtp_host, config.smtp_port, timeout=8) as smtp:
        smtp.send_message(message)
