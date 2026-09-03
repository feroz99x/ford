import json
import os
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from airflow.sdk import Variable

from include.logging_config import get_logger

logger = get_logger(__name__)

# Same secret-backed Airflow Variable used across the workflow.
SECRET_VARIABLE = "astro-cap-rv-uk-workflow"

# Deployment environment (dev/prod/local), set on the image by the Dockerfile
ENVIRONMENT = os.environ.get("ENVIRONMENT", "local").upper()


def _get_email_config():
    """Read SMTP settings + bulkmail accounts from the secret-backed Variable.

    The sender and bulkmail recipient are stored as secrets (not hard-coded) so
    DEV/PROD can point at different mailboxes/distribution lists without a code
    change. The PSER relay requires authentication over implicit TLS (SMTP_SSL +
    login), so the sender mailbox password is also read from the secret. Expected
    keys in the JSON Variable:
        smtp_host            - Ford SMTP relay host
        smtp_port            - relay port (defaults to 465, the implicit-TLS port)
        email_from           - registered sender (env-specific, e.g. EURVSMTP@ford.com)
        smtp_email_password  - password for the sender mailbox (PSER auth)
        email_to             - bulkmail address or list of recipients
    """
    try:
        raw = json.loads(Variable.get(SECRET_VARIABLE))
    except Exception as e:  # missing/invalid Variable must not crash the task
        logger.error("Could not load email config from Variable '%s': %s", SECRET_VARIABLE, e)
        raw = {}

    recipients = raw.get("email_to", [])
    if isinstance(recipients, str):
        recipients = [r.strip() for r in recipients.split(",") if r.strip()]

    return {
        "smtp_host": raw.get("smtp_host"),
        "smtp_port": int(raw.get("smtp_port", 465)),
        "email_from": raw.get("email_from"),
        "smtp_email_password": raw.get("smtp_email_password"),
        "email_to": recipients,
    }


# ─── SHARED EMAIL TEMPLATE ────────────────────────────────────────────────────
# One consistent, moderate style for every workflow email. Only the accent
# colour and icon change with status; layout stays identical.

_STATUS_ACCENT = {
    "success": "#357a38",   # muted green
    "failure": "#c0392b",   # muted red
    "warning": "#d68910",   # muted amber
}
_STATUS_ICON = {
    "success": "\u2714",    # heavy check
    "failure": "\u2716",    # heavy multiplication x
    "warning": "\u26A0",    # warning sign
}

# Shared sub-table styling, reused by callers building data tables (sizes/errors).
SECTION_HEADING_STYLE = "font-size:15px;color:#333;margin:22px 0 4px;"
TABLE_STYLE = "border-collapse:collapse;width:100%;font-size:13px;margin-top:6px;"
TH_STYLE = "background-color:#f0f0f0;text-align:left;padding:8px;border:1px solid #ddd;"
TD_STYLE = "padding:8px;border:1px solid #ddd;"


def render_email_html(status, heading, subtitle="", detail_rows=None, sections=None, footer=None):
    """Render the shared HTML shell used by every workflow email.

    Args:
        status: 'success' | 'failure' | 'warning' — selects the accent colour.
        heading: main title shown in the coloured header bar.
        subtitle: small text under the heading (e.g. cap_date or reason).
        detail_rows: list of (label, value) tuples for the summary table.
        sections: list of HTML fragments rendered below the summary.
        footer: optional muted footer text.
    """
    accent = _STATUS_ACCENT.get(status, "#555555")
    icon = _STATUS_ICON.get(status, "")
    detail_rows = detail_rows or []
    sections = sections or []

    rows_html = "".join(
        "<tr>"
        f"<td style='padding:6px 0;color:#666;width:130px;vertical-align:top;'>{label}</td>"
        f"<td style='padding:6px 0;color:#333;font-weight:600;'>{value}</td>"
        "</tr>"
        for label, value in detail_rows
    )
    subtitle_html = (
        f"<p style='margin:4px 0 0;font-size:13px;opacity:0.9;'>{subtitle}</p>"
        if subtitle else ""
    )
    footer_html = (
        "<div style='background-color:#f7f7f7;padding:12px 24px;font-size:12px;"
        f"color:#999;border-top:1px solid #eee;'>{footer}</div>"
        if footer else ""
    )

    return (
        "<div style='font-family:Segoe UI,Arial,sans-serif;max-width:640px;margin:0 auto;"
        "border:1px solid #e0e0e0;border-radius:8px;overflow:hidden;'>"
        f"<div style='background-color:{accent};color:#ffffff;padding:16px 24px;'>"
        f"<h2 style='margin:0;font-size:20px;'>{icon} {heading} [{ENVIRONMENT}]</h2>"
        f"{subtitle_html}"
        "</div>"
        "<div style='padding:24px;color:#333333;'>"
        f"<table style='width:100%;border-collapse:collapse;font-size:14px;'>{rows_html}</table>"
        f"{''.join(sections)}"
        "</div>"
        f"{footer_html}"
        "</div>"
    )


def send_email(subject, html_body, recipients=None):
    """Send an HTML email via the Ford SMTP relay.

    Single dispatch point for the workflow's success/failure notifications.
    Transport errors are logged and swallowed (not raised): an unreachable relay
    must not turn a successful run red nor mask the real failure on a failed run.
    The fully rendered message is always logged so the content survives even if
    delivery fails.

    Args:
        subject: Email subject line.
        html_body: HTML string for the email body.
        recipients: Optional list[str] override. Falls back to the bulkmail
            address configured in the secret-backed Variable.
    """
    config = _get_email_config()
    sender = config["email_from"]
    password = config["smtp_email_password"]
    to_addrs = recipients or config["email_to"]

    # Prefix the subject with the deployment environment (DEV: / PROD: / LOCAL:)
    subject = f"{ENVIRONMENT}: {subject}"

    logger.info("Preparing email | From: %s | To: %s | Subject: %s", sender, to_addrs, subject)
    logger.debug("Email HTML body:\n%s", html_body)

    if not config["smtp_host"]:
        logger.error(
            "SMTP host not configured in Variable '%s' (key 'smtp_host') \u2014 "
            "email logged only, not delivered.",
            SECRET_VARIABLE,
        )
        return

    if not sender:
        logger.error(
            "Sender not configured in Variable '%s' (key 'email_from') \u2014 "
            "email logged only, not delivered.",
            SECRET_VARIABLE,
        )
        return

    if not password:
        logger.error(
            "SMTP password not configured in Variable '%s' (key "
            "'smtp_email_password') \u2014 email logged only, not delivered.",
            SECRET_VARIABLE,
        )
        return

    if not to_addrs:
        logger.error(
            "No recipients configured in Variable '%s' (key 'email_to') \u2014 "
            "email logged only, not delivered.",
            SECRET_VARIABLE,
        )
        return

    try:
        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = sender
        message["To"] = ", ".join(to_addrs)
        message.attach(MIMEText(html_body, "html"))

        # Connect over implicit TLS from the first byte (SMTP_SSL), so nothing
        # (including the login) ever crosses the wire in cleartext. An explicit
        # SSL context enforces certificate verification and TLS 1.2+ (rejecting
        # SSL 3.0 / TLS 1.0 / 1.1). Each step is logged (no credentials) so a
        # "Connection unexpectedly closed" failure points at the exact step.
        # Remediates CWE-319: no plaintext SMTP / STARTTLS upgrade window.
        ssl_context = ssl.create_default_context()  # CERT_REQUIRED + hostname check
        ssl_context.minimum_version = ssl.TLSVersion.TLSv1_2
        logger.info("Connecting to SMTP relay (implicit TLS) %s:%s", config["smtp_host"], config["smtp_port"])
        server = smtplib.SMTP_SSL(
            config["smtp_host"], config["smtp_port"], timeout=30, context=ssl_context
        )
        try:
            logger.info("SMTP_SSL connected; sending EHLO")
            code, resp = server.ehlo()
            logger.info("EHLO response: %s %s", code, resp)

            logger.info("Authenticating as %s", sender)
            server.login(sender, password)

            logger.info("Authenticated; sending message")
            server.sendmail(sender, to_addrs, message.as_string())
            server.quit()
        except Exception:
            # Use close() (not quit()) on error: quit() would try to send QUIT
            # over an already-broken socket and raise "please run connect()
            # first", masking the real handshake/transport error.
            try:
                server.close()
            except Exception:
                pass
            raise

        logger.info("Email sent successfully to %s", to_addrs)
    except Exception as e:
        logger.error(
            "Failed to send email (subject=%s) via %s:%s: %s",
            subject, config.get("smtp_host"), config.get("smtp_port"), e,
        )
