from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
from html import escape
from typing import Protocol
from urllib.parse import quote

from app.core.config import settings


class EmailSender(Protocol):
    def send(self, to: str, subject: str, text: str, html: str) -> None: ...


class GmailSMTPSender:
    def __init__(
        self,
        host: str,
        port: int,
        user: str,
        password: str,
        from_email: str,
        from_name: str,
    ) -> None:
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.from_email = from_email
        self.from_name = from_name

    def build_message(self, to: str, subject: str, text: str, html: str) -> EmailMessage:
        message = EmailMessage()
        message["From"] = formataddr((self.from_name, self.from_email))
        message["To"] = to
        message["Subject"] = subject
        message.set_content(text)
        message.add_alternative(html, subtype="html")
        return message

    def send(self, to: str, subject: str, text: str, html: str) -> None:
        message = self.build_message(to, subject, text, html)
        with smtplib.SMTP(self.host, self.port, timeout=10) as smtp:
            smtp.ehlo()
            smtp.starttls(context=ssl.create_default_context())
            smtp.ehlo()
            smtp.login(self.user, self.password)
            smtp.send_message(message)


def get_email_sender() -> EmailSender:
    if not settings.smtp_user or not settings.smtp_password:
        raise RuntimeError("SMTP_USER and SMTP_PASSWORD must be configured")
    return GmailSMTPSender(
        host=settings.smtp_host,
        port=settings.smtp_port,
        user=settings.smtp_user,
        password=settings.smtp_password,
        from_email=settings.smtp_from_email or settings.smtp_user,
        from_name=settings.smtp_from_name,
    )


def _layout(title: str, heading: str, body: str, cta_label: str, link: str, note: str) -> str:
    safe_heading = escape(heading)
    safe_note = escape(note)
    return f"""<!doctype html>
<html>
  <body style="margin:0;background:#f7f4ed;font-family:Arial,sans-serif;color:#12223f">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
      <tr><td align="center" style="padding:32px 12px">
        <table role="presentation" width="100%" style="max-width:560px;background:#fffdf8;border:1px solid #e8e3d8;border-radius:18px">
          <tr><td style="padding:30px 32px">
            <div style="font-size:13px;font-weight:bold;letter-spacing:2px;color:#7767e8">STORYMON</div>
            <h1 style="font-size:26px;margin:14px 0 12px">{safe_heading}</h1>
            <div style="font-size:15px;line-height:1.6;color:#3f495a">{body}</div>
            <p style="margin:26px 0">
              <a href="{escape(link)}" style="background:#12223f;color:#ffffff;text-decoration:none;padding:13px 20px;border-radius:10px;font-weight:bold;display:inline-block">{escape(cta_label)}</a>
            </p>
            <p style="font-size:12px;line-height:1.5;color:#6d7480">{safe_note}</p>
            <p style="font-size:11px;color:#8a8f98;margin-top:24px">StoryMon · Your memories, made magical</p>
          </td></tr>
        </table>
      </td></tr>
    </table>
  </body>
</html>"""


def render_verification_email(name: str, link: str) -> tuple[str, str, str]:
    subject = "Confirm your StoryMon email"
    text = (
        f"Hi {name},\n\n"
        "Welcome to StoryMon. Confirm your email to activate your account:\n\n"
        f"{link}\n\n"
        "This link expires in 24 hours. If you did not sign up, ignore this email.\n"
    )
    html = _layout(
        subject,
        "Confirm your email",
        f"<p>Hi {escape(name)},</p><p>Welcome to StoryMon. Confirm your email to activate your account.</p>",
        "Confirm my email",
        link,
        "This link expires in 24 hours. If you did not sign up, ignore this email.",
    )
    return subject, text, html


def render_reset_email(name: str, link: str) -> tuple[str, str, str]:
    subject = "Reset your StoryMon password"
    text = (
        f"Hi {name},\n\n"
        "We received a request to reset your StoryMon password:\n\n"
        f"{link}\n\n"
        "This link expires in 30 minutes and can be used once. "
        "If you did not request this, you can ignore this email.\n"
    )
    html = _layout(
        subject,
        "Reset your password",
        f"<p>Hi {escape(name)},</p><p>We received a request to reset your StoryMon password.</p>",
        "Choose a new password",
        link,
        "This link expires in 30 minutes and can be used once. If you did not request this, ignore this email.",
    )
    return subject, text, html


def render_family_invite_email(
    inviter_name: str, circle_name: str, link: str
) -> tuple[str, str, str]:
    subject = f"{inviter_name} invited you to {circle_name} on StoryMon"
    text = (
        f"Hi,\n\n"
        f"{inviter_name} invited you to join the family circle “{circle_name}” on StoryMon.\n\n"
        f"Join here: {link}\n\n"
        "This invitation expires in 7 days. If you were not expecting it, ignore this email.\n"
    )
    html = _layout(
        subject,
        f"Join {circle_name}",
        (
            f"<p>{escape(inviter_name)} invited you to join the family circle "
            f"<strong>{escape(circle_name)}</strong> on StoryMon.</p>"
        ),
        "Join the family circle",
        link,
        "This invitation expires in 7 days. If you were not expecting it, ignore this email.",
    )
    return subject, text, html


def render_account_exists_email(name: str, login_url: str, reset_url: str) -> tuple[str, str, str]:
    subject = "You already have a StoryMon account"
    text = (
        f"Hi {name},\n\n"
        "Someone tried to create a StoryMon account with this email, but one already exists.\n\n"
        f"Log in: {login_url}\n"
        f"Forgot your password? {reset_url}\n\n"
        "If this was not you, you can ignore this email.\n"
    )
    html = _layout(
        subject,
        "Your account is already here",
        f"<p>Hi {escape(name)},</p><p>Someone tried to create a StoryMon account with this email, but one already exists.</p>",
        "Log in to StoryMon",
        login_url,
        f"Forgot your password? {reset_url}",
    )
    return subject, text, html


def send_verification_email(sender: EmailSender, to: str, name: str, token: str) -> None:
    link = f"{settings.frontend_base_url}/verify-email?token={quote(token)}"
    subject, text, html = render_verification_email(name, link)
    sender.send(to, subject, text, html)


def send_reset_email(sender: EmailSender, to: str, name: str, token: str) -> None:
    link = f"{settings.frontend_base_url}/reset-password?token={quote(token)}"
    subject, text, html = render_reset_email(name, link)
    sender.send(to, subject, text, html)


def send_family_invite_email(
    sender: EmailSender,
    to: str,
    inviter_name: str,
    circle_name: str,
    token: str,
) -> None:
    link = f"{settings.frontend_base_url}/accept-invite?token={quote(token)}"
    subject, text, html = render_family_invite_email(inviter_name, circle_name, link)
    sender.send(to, subject, text, html)


def send_account_exists_email(sender: EmailSender, to: str, name: str) -> None:
    login_url = f"{settings.frontend_base_url}/"
    reset_url = f"{settings.frontend_base_url}/forgot-password"
    subject, text, html = render_account_exists_email(name, login_url, reset_url)
    sender.send(to, subject, text, html)
