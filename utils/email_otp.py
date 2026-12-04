"""
email_otp.py
-------------
Real email delivery through Brevo's HTTPS transactional API.

Why the API and not SMTP?  Render's free web services block outbound SMTP
ports (25 / 465 / 587), so smtplib would just time out in production. Brevo's
API goes over normal HTTPS (port 443), which works on every plan.

Environment variables
    BREVO_API_KEY        API key from Brevo  (SMTP & API -> API Keys), starts with "xkeysib-"
    BREVO_SENDER_EMAIL   a sender you have VERIFIED in Brevo (Senders & IP -> Senders)
    BREVO_SENDER_NAME    display name (default "Health Digital Twin")

If the key / sender are missing, send_email() returns False and the caller
decides what to do (the app only shows the OTP on screen when ALLOW_DEMO_OTP=1).
"""

import os
import base64
import secrets
from html import escape
from datetime import datetime, timedelta

import requests

BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"
OTP_VALIDITY_MINUTES = 10


def _cfg():
    return (
        os.environ.get("BREVO_API_KEY", "").strip(),
        os.environ.get("BREVO_SENDER_EMAIL", "").strip(),
        os.environ.get("BREVO_SENDER_NAME", "Health Digital Twin").strip(),
    )


def email_configured():
    key, sender, _ = _cfg()
    return bool(key and sender)


def generate_otp():
    return f"{secrets.randbelow(900000) + 100000}"


def get_expiry():
    return (datetime.now() + timedelta(minutes=OTP_VALIDITY_MINUTES)).strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------------
# HTML email template (inline styles only - email clients ignore <style>)
# ---------------------------------------------------------------------
def _html_wrap(title, inner_html):
    return f"""\
<!doctype html>
<html><body style="margin:0;padding:0;background:#e8f6f5;font-family:Segoe UI,Arial,sans-serif;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#e8f6f5;padding:32px 12px;">
    <tr><td align="center">
      <table role="presentation" width="520" cellspacing="0" cellpadding="0"
             style="max-width:520px;width:100%;background:#ffffff;border-radius:20px;overflow:hidden;
                    box-shadow:0 10px 30px rgba(15,118,110,.15);">
        <tr><td style="background:linear-gradient(135deg,#0d9488,#0ea5e9);padding:26px 30px;">
          <div style="color:#fff;font-size:22px;font-weight:700;letter-spacing:.3px;">&#9825; HealthTwin</div>
          <div style="color:rgba(255,255,255,.85);font-size:13px;margin-top:4px;">{escape(title)}</div>
        </td></tr>
        <tr><td style="padding:30px;color:#0f2a33;font-size:15px;line-height:1.6;">{inner_html}</td></tr>
        <tr><td style="padding:16px 30px 24px;color:#7a8d96;font-size:12px;border-top:1px solid #e6eef0;">
          AI Personalized Health Digital Twin &middot; informational use only, not a medical diagnosis.
        </td></tr>
      </table>
    </td></tr>
  </table>
</body></html>"""


def _otp_html(otp_code, heading, validity):
    inner = f"""
      <p style="margin:0 0 14px;">{escape(heading)}</p>
      <div style="text-align:center;margin:22px 0;">
        <span style="display:inline-block;font-size:34px;font-weight:700;letter-spacing:10px;
                     color:#0f766e;background:#e6f7f5;border:1px dashed #14b8a6;
                     border-radius:14px;padding:14px 22px;">{escape(otp_code)}</span>
      </div>
      <p style="margin:0 0 6px;">This code is valid for <b>{validity} minutes</b>.</p>
      <p style="margin:0;color:#7a8d96;font-size:13px;">If you did not request this, you can safely ignore this email.</p>"""
    return inner


def send_otp_email(to_email, otp_code, purpose="register"):
    """Returns True if the email was accepted by Brevo, else False."""
    subjects = {
        "register": ("Your Health Digital Twin verification code", "Verify your email address"),
        "login": ("Your Health Digital Twin login OTP", "Your one-time login code"),
        "reset": ("Your Health Digital Twin password reset code", "Reset your password"),
    }
    subject, heading = subjects.get(purpose, subjects["register"])
    text = (
        f"Your OTP code is: {otp_code}\n\n"
        f"This code is valid for {OTP_VALIDITY_MINUTES} minutes.\n"
        f"If you did not request this, you can safely ignore this email."
    )
    html = _html_wrap(heading, _otp_html(otp_code, heading, OTP_VALIDITY_MINUTES))
    return send_email(to_email, subject, text, html=html)


def send_alert_email(to_email, name, lines):
    text = (
        f"Hi {name},\n\nYour latest health check-in shows a critically high predicted risk:\n\n"
        + "\n".join(f"- {l}" for l in lines)
        + "\n\nPlease consider consulting a healthcare professional soon.\n\n- AI Health Digital Twin"
    )
    items = "".join(f"<li style='margin:4px 0;'>{escape(l)}</li>" for l in lines)
    inner = (
        f"<p>Hi {escape(name)},</p>"
        "<p>Your latest check-in shows a <b style='color:#dc2626;'>critically high</b> predicted risk:</p>"
        f"<ul style='padding-left:20px;'>{items}</ul>"
        "<p>Please consider consulting a healthcare professional soon.</p>"
    )
    return send_email(to_email, "Critical Health Risk Alert", text,
                      html=_html_wrap("Health risk alert", inner))


def send_welcome_email(to_email, name):
    inner = (
        f"<p>Hi {escape(name)}, welcome aboard!</p>"
        "<p>Your email is verified and your Digital Twin is ready. Log your first health check-in, "
        "add your patient profile and photo, and download your personalised PDF report.</p>"
    )
    return send_email(to_email, "Welcome to Health Digital Twin",
                      f"Hi {name}, your email is verified and your Digital Twin is ready.",
                      html=_html_wrap("Welcome", inner))


def send_report_email(to_email, name, pdf_bytes, filename="Patient_Health_Report.pdf"):
    inner = (
        f"<p>Hi {escape(name)},</p>"
        "<p>Your patient profile &amp; health report is attached as a PDF. "
        "You can share it with your doctor.</p>"
    )
    return send_email(
        to_email, "Your Patient Health Report (PDF)",
        f"Hi {name}, your patient profile and health report is attached.",
        html=_html_wrap("Your report", inner),
        attachments=[(filename, pdf_bytes)],
    )


# ---------------------------------------------------------------------
# Core sender
# ---------------------------------------------------------------------
def send_email(to_email, subject, body, html=None, attachments=None):
    """
    Send one transactional email through Brevo.
    attachments: list of (filename, bytes).
    Returns True on success, False on any failure (details are printed to the log).
    """
    api_key, sender_email, sender_name = _cfg()
    if not api_key or not sender_email:
        print("[email] BREVO_API_KEY / BREVO_SENDER_EMAIL not set - email not sent.")
        return False

    payload = {
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": to_email}],
        "subject": subject,
        "textContent": body,
    }
    if html:
        payload["htmlContent"] = html
    if attachments:
        payload["attachment"] = [
            {"name": fn, "content": base64.b64encode(data).decode("ascii")}
            for fn, data in attachments
        ]

    try:
        resp = requests.post(
            BREVO_API_URL,
            json=payload,
            headers={"api-key": api_key, "accept": "application/json",
                     "content-type": "application/json"},
            timeout=15,
        )
    except requests.RequestException as e:
        print(f"[email] Network error talking to Brevo: {e}")
        return False

    if resp.status_code in (200, 201, 202):
        return True

    # 401 here usually means Brevo's "authorised IPs" blocking is on - see DEPLOY.md
    print(f"[email] Brevo rejected the request ({resp.status_code}): {resp.text[:300]}")
    return False
