"""SMTP email delivery module."""

import logging
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List, Optional, Union

logger = logging.getLogger(__name__)


class EmailDispatcher:
    """Handles secure SMTP dispatch of multipart HTML/plain-text emails."""

    def __init__(
        self,
        smtp_host: Optional[str] = None,
        smtp_port: Optional[int] = None,
        smtp_user: Optional[str] = None,
        smtp_password: Optional[str] = None,
        use_tls: bool = True,
    ):
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port or (587 if use_tls else 465)
        self.smtp_user = smtp_user
        self.smtp_password = smtp_password
        self.use_tls = use_tls

    def send_report(
        self,
        sender: str,
        recipients: Union[str, List[str]],
        subject: str,
        html_content: str,
        text_content: Optional[str] = None,
    ) -> bool:
        """Send multipart email to one or multiple recipients."""
        if isinstance(recipients, str):
            recipient_list = [r.strip() for r in recipients.split(",") if r.strip()]
        else:
            recipient_list = recipients

        if not recipient_list:
            logger.error("No recipient email addresses provided.")
            return False

        if not self.smtp_host or not self.smtp_user or not self.smtp_password:
            logger.error("SMTP configuration is incomplete. Check your .env credentials.")
            return False

        # Construct MIME Message
        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = sender
        message["To"] = ", ".join(recipient_list)

        # Attach text part first (fallback), then HTML part
        if text_content:
            part_text = MIMEText(text_content, "plain", "utf-8")
            message.attach(part_text)

        part_html = MIMEText(html_content, "html", "utf-8")
        message.attach(part_html)

        try:
            logger.info("Connecting to SMTP server %s:%d...", self.smtp_host, self.smtp_port)
            context = ssl.create_default_context()

            if self.use_tls:
                with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                    server.ehlo()
                    server.starttls(context=context)
                    server.ehlo()
                    server.login(self.smtp_user, self.smtp_password)
                    server.sendmail(sender, recipient_list, message.as_string())
            else:
                with smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, context=context) as server:
                    server.login(self.smtp_user, self.smtp_password)
                    server.sendmail(sender, recipient_list, message.as_string())

            logger.info("Successfully sent weekly report to %s", recipient_list)
            return True

        except Exception as exc:
            logger.error("Failed to send email: %s", exc)
            return False
