"""Password-reset email delivery.

When SMTP_HOST is configured the reset link is sent over SMTP. Without an
SMTP server (local development / tests) the link is written to the service log
so the flow can still be exercised without a paid email provider. The token is
never returned in the HTTP response, so account enumeration stays impossible.
"""

import logging
import os
import smtplib
from email.message import EmailMessage

logger = logging.getLogger("apexflow.auth")


def send_password_reset(email: str, reset_link: str) -> str:
    """Deliver the reset link. Returns the delivery channel used."""
    host = os.getenv("SMTP_HOST", "").strip()
    if not host:
        logger.warning("Password reset link for %s: %s", email, reset_link)
        return "log"
    port = int(os.getenv("SMTP_PORT", "587"))
    username = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "")
    sender = os.getenv("SMTP_FROM", "no-reply@apexflow.local")
    use_tls = os.getenv("SMTP_STARTTLS", "true").lower() not in ("0", "false", "no")
    message = EmailMessage()
    message["Subject"] = "Reset your ApexFlow password"
    message["From"] = sender
    message["To"] = email
    message.set_content(
        "We received a request to reset your ApexFlow password.\n\n"
        f"Open this link within one hour to choose a new password:\n{reset_link}\n\n"
        "If you did not request this, you can ignore this email."
    )
    with smtplib.SMTP(host, port, timeout=10) as smtp:
        if use_tls:
            smtp.starttls()
        if username:
            smtp.login(username, password)
        smtp.send_message(message)
    return "smtp"
