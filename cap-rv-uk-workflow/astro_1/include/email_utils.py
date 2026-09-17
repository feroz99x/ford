import json
import logging
import os
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

logger = logging.getLogger(__name__)

SECRET_VARIABLE = "astro-cap-rv-uk-workflow"
ENVIRONMENT = os.environ.get("ENVIRONMENT", "local").upper()

_STATUS_ACCENT = {
    "success": "#357a38",
    "failure": "#c0392b",
    "warning": "#d68910",
}
_STATUS_ICON = {
    "success": "\u2714",
    "failure": "\u2716",
    "warning": "\u26A0",
}

SECTION_HEADING_STYLE = "font-size:15px;color:#333;margin:22px 0 4px;"
TABLE_STYLE = "border-collapse:collapse;width:100%;font-size:13px;margin-top:6px;"
TH_STYLE = "background-color:#f0f0f0;text-align:left;padding:8px;border:1px solid #ddd;"
TD_STYLE = "padding:8px;border:1px solid #ddd;"


def _parse_recipients(value) -> list[str]:
    if not value:
        return []
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def _get_email_config():
    """Read SMTP settings from the shared secret-backed Airflow Variable."""
    from airflow.sdk import Variable

    try:
        raw = json.loads(Variable.get(SECRET_VARIABLE))
    except Exception as exc:
        logger.error(
            "Could not load email config from Variable '%s': %s",
            SECRET_VARIABLE,
            exc,
        )
        raw = {}

    return {
        "smtp_host": raw.get("smtp_host"),
        "smtp_port": int(raw.get("smtp_port", 465)),
        "email_from": raw.get("email_from"),
        "smtp_email_password": raw.get("smtp_email_password"),
        "email_to": _parse_recipients(raw.get("email_to")),
    }


def render_email_html(
    status,
    heading,
    subtitle="",
    detail_rows=None,
    sections=None,
    footer=None,
):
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
        if subtitle
        else ""
    )
    footer_html = (
        "<div style='background-color:#f7f7f7;padding:12px 24px;font-size:12px;"
        f"color:#999;border-top:1px solid #eee;'>{footer}</div>"
        if footer
        else ""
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
    """Send HTML email via Ford SMTP relay. Transport errors are logged, not raised."""
    config = _get_email_config()
    sender = config["email_from"]
    password = config["smtp_email_password"]
    to_addrs = recipients or config["email_to"]

    subject = f"{ENVIRONMENT}: {subject}"

    logger.info(
        "Preparing email | From: %s | To: %s | Subject: %s",
        sender,
        to_addrs,
        subject,
    )

    if not config["smtp_host"]:
        logger.error("SMTP host not configured — email logged only, not delivered.")
        return
    if not sender:
        logger.error("email_from not configured — email logged only, not delivered.")
        return
    if not password:
        logger.error("smtp_email_password not configured — email logged only, not delivered.")
        return
    if not to_addrs:
        logger.error("No recipients configured — email logged only, not delivered.")
        return

    try:
        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = sender
        message["To"] = ", ".join(to_addrs)
        message.attach(MIMEText(html_body, "html"))

        ssl_context = ssl.create_default_context()
        ssl_context.minimum_version = ssl.TLSVersion.TLSv1_2
        server = smtplib.SMTP_SSL(
            config["smtp_host"],
            config["smtp_port"],
            timeout=30,
            context=ssl_context,
        )
        try:
            server.ehlo()
            server.login(sender, password)
            server.sendmail(sender, to_addrs, message.as_string())
            server.quit()
        except Exception:
            try:
                server.close()
            except Exception:
                pass
            raise

        logger.info("Email sent successfully to %s", to_addrs)
    except Exception as exc:
        logger.error("Failed to send email (subject=%s): %s", subject, exc)
