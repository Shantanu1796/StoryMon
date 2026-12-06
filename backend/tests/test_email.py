from app.services.email import (
    GmailSMTPSender,
    render_account_exists_email,
    render_family_invite_email,
    render_reset_email,
    render_verification_email,
)

LINK = "https://storymon.test/verify-email?token=abc123"


def test_verification_email_contains_name_and_link():
    subject, text, html = render_verification_email("Maya", LINK)
    assert subject == "Confirm your StoryMon email"
    assert "Maya" in text
    assert LINK in text
    assert LINK in html
    assert "24 hours" in text


def test_reset_email_contains_link_and_expiry():
    subject, text, html = render_reset_email("Maya", "https://storymon.test/reset-password?token=xyz")
    assert subject == "Reset your StoryMon password"
    assert "30 minutes" in text
    assert "reset-password?token=xyz" in html


def test_account_exists_email_has_login_and_reset_links():
    subject, text, html = render_account_exists_email(
        "Maya",
        "https://storymon.test/",
        "https://storymon.test/forgot-password",
    )
    assert "already have" in subject.lower()
    assert "https://storymon.test/" in text
    assert "https://storymon.test/forgot-password" in html


def test_family_invite_email_contains_circle_and_link():
    subject, text, html = render_family_invite_email(
        "Maya", "Sunday cousins", "https://storymon.test/accept-invite?token=abc"
    )
    assert "Sunday cousins" in subject
    assert "Maya" in text
    assert "https://storymon.test/accept-invite?token=abc" in html
    assert "7 days" in text


def test_sender_builds_multipart_message():
    sender = GmailSMTPSender(
        host="smtp.gmail.com",
        port=587,
        user="test@example.com",
        password="secret",
        from_email="test@example.com",
        from_name="StoryMon",
    )
    message = sender.build_message("maya@example.com", "Hi", "plain", "<p>html</p>")
    assert message["To"] == "maya@example.com"
    assert message["Subject"] == "Hi"
    assert "StoryMon" in message["From"]
    assert message.is_multipart()
