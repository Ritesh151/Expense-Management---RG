import logging
from dataclasses import dataclass
from email.message import EmailMessage

import aiosmtplib

from app.core.config import Settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EmailDeliveryResult:
    """Represents the actual outcome of an email delivery attempt."""

    sent: bool
    detail: str


class EmailService:
    """Async SMTP email delivery service with safe error handling and en/gu templates."""

    _TEMPLATES: dict[str, dict[str, tuple[str, str]]] = {
        "verify_email": {
            "en": (
                "Verify your Expense Manager email",
                "Use this verification link to confirm your email: {link}",
            ),
            "gu": (
                "તમારો Expense Manager ઇમેઇલ ચકાસો",
                "તમારો ઇમેઇલ ચકાસવા માટે આ લિંકનો ઉપયોગ કરો: {link}",
            ),
        },
        "reset_password": {
            "en": (
                "Reset your Expense Manager password",
                "Use this link to reset your password: {link}",
            ),
            "gu": (
                "તમારો Expense Manager પાસવર્ડ રીસેટ કરો",
                "પાસવર્ડ રીસેટ કરવા માટે આ લિંકનો ઉપયોગ કરો: {link}",
            ),
        },
        "recurring_due": {
            "en": (
                "Recurring transaction reminder: {title}",
                "Your scheduled {tx_type} '{title}' is due on {due_date}.",
            ),
            "gu": (
                "રિકરિંગ વ્યવહાર રિમાઇન્ડર: {title}",
                "તમારો નિર્ધારિત {tx_type} '{title}' {due_date} ના રોજ બાકી છે.",
            ),
        },
    }

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def send_localized_email(
        self,
        *,
        to_email: str,
        template_key: str,
        locale: str = "en",
        **kwargs: str,
    ) -> EmailDeliveryResult:
        lang = "gu" if locale == "gu" else "en"
        tpl = self._TEMPLATES.get(template_key, {}).get(lang)
        if tpl is None:
            tpl = ("Expense Manager Notification", "")
        subject = tpl[0].format(**kwargs)
        body = tpl[1].format(**kwargs)
        return await self.send_email(to_email=to_email, subject=subject, text_body=body)

    async def send_email(
        self,
        *,
        to_email: str,
        subject: str,
        text_body: str,
    ) -> EmailDeliveryResult:
        """Send an email via configured SMTP server without exposing secrets."""
        if not self._settings.SMTP_ENABLED:
            logger.info("SMTP delivery skipped (SMTP_ENABLED=false) for subject '%s'", subject)
            return EmailDeliveryResult(sent=False, detail="SMTP delivery is disabled")

        if not self._settings.SMTP_HOST or not self._settings.SMTP_FROM_EMAIL:
            logger.warning("SMTP enabled but SMTP_HOST or SMTP_FROM_EMAIL is missing")
            return EmailDeliveryResult(sent=False, detail="SMTP configuration is incomplete")

        message = EmailMessage()
        message["From"] = self._settings.SMTP_FROM_EMAIL
        message["To"] = to_email
        message["Subject"] = subject
        message.set_content(text_body)

        try:
            await aiosmtplib.send(
                message,
                hostname=self._settings.SMTP_HOST,
                port=self._settings.SMTP_PORT,
                username=self._settings.SMTP_USERNAME or None,
                password=self._settings.SMTP_PASSWORD or None,
                start_tls=self._settings.SMTP_USE_TLS,
                timeout=10,
            )
            logger.info("Delivered email '%s'", subject)
            return EmailDeliveryResult(sent=True, detail="Delivered")
        except Exception:
            logger.exception("SMTP email delivery failed for subject '%s'", subject)
            return EmailDeliveryResult(sent=False, detail="SMTP delivery failed")

    async def send_verification_email(
        self,
        *,
        to_email: str,
        raw_token: str,
    ) -> EmailDeliveryResult:
        """Send an email verification link containing a single-use token."""
        verify_url = (
            f"{self._settings.FRONTEND_BASE_URL.rstrip('/')}/verify-email?token={raw_token}"
        )
        body = (
            "Welcome to Expense Manager.\n\n"
            "Verify your email address using the link below:\n"
            f"{verify_url}\n\n"
            "This link is single-use and expires automatically."
        )
        return await self.send_email(
            to_email=to_email,
            subject="Verify your Expense Manager email",
            text_body=body,
        )

    async def send_password_reset_email(
        self,
        *,
        to_email: str,
        raw_token: str,
    ) -> EmailDeliveryResult:
        """Send a password reset link containing a single-use token."""
        reset_url = (
            f"{self._settings.FRONTEND_BASE_URL.rstrip('/')}/reset-password?token={raw_token}"
        )
        body = (
            "A password reset was requested for your Expense Manager account.\n\n"
            "Reset your password using the link below:\n"
            f"{reset_url}\n\n"
            "If you did not request this, you can safely ignore this email."
        )
        return await self.send_email(
            to_email=to_email,
            subject="Reset your Expense Manager password",
            text_body=body,
        )
