"""SMTP enquiry delivery with resilient Gmail-friendly defaults."""

from __future__ import annotations

import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
from typing import Callable

from fastapi import HTTPException

logger = logging.getLogger("omnivibe.email")

ENQUIRY_RECIPIENT = "akshayush007@gmail.com"


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip().strip('"').strip("'")


def smtp_config_status() -> dict[str, object]:
    """Report whether SMTP is configured, without exposing secrets."""
    host = _env("SMTP_HOST")
    username = _env("SMTP_USERNAME")
    password = _env("SMTP_PASSWORD")
    sender = _env("SMTP_FROM", username)
    port_raw = _env("SMTP_PORT", "587")
    use_ssl_raw = _env("SMTP_USE_SSL")

    missing = [
        key
        for key, value in (
            ("SMTP_HOST", host),
            ("SMTP_USERNAME", username),
            ("SMTP_PASSWORD", password),
            ("SMTP_FROM", sender),
        )
        if not value
    ]

    try:
        port = int(port_raw or "587")
    except ValueError:
        port = None
        missing.append("SMTP_PORT")

    return {
        "configured": not missing,
        "missing": missing,
        "host": host or None,
        "port": port,
        "use_ssl": _resolve_use_ssl(port, use_ssl_raw) if port is not None else None,
        "username_set": bool(username),
        "password_set": bool(password),
        "password_length": len(password.replace(" ", "")) if password else 0,
        "from": sender or None,
        "recipient": ENQUIRY_RECIPIENT,
    }


def _resolve_use_ssl(port: int, use_ssl_raw: str) -> bool:
    if use_ssl_raw:
        return use_ssl_raw.lower() in {"1", "true", "yes", "on"}
    # Gmail and most providers use implicit TLS on 465.
    return port == 465


def _normalize_password(password: str) -> str:
    # Gmail app passwords are often copied with spaces; SMTP expects 16 chars.
    return "".join(password.split())


def build_enquiry_message(*, name: str, reply_to: str, body: str) -> EmailMessage:
    sender = _env("SMTP_FROM", _env("SMTP_USERNAME"))
    message = EmailMessage()
    message["Subject"] = f"OMNIVIBE ENQUIRY — {name.strip()}"
    message["From"] = formataddr(("Omnivibe Enquiries", sender))
    message["To"] = ENQUIRY_RECIPIENT
    message["Reply-To"] = reply_to
    message.set_content(body)
    return message


def _attempt_send(
    *,
    host: str,
    port: int,
    username: str,
    password: str,
    message: EmailMessage,
    use_ssl: bool,
) -> None:
    context = ssl.create_default_context()
    if use_ssl:
        with smtplib.SMTP_SSL(host, port, timeout=30, context=context) as client:
            client.ehlo()
            client.login(username, password)
            client.send_message(message)
        return

    with smtplib.SMTP(host, port, timeout=30) as client:
        client.ehlo()
        client.starttls(context=context)
        client.ehlo()
        client.login(username, password)
        client.send_message(message)


def send_enquiry_email_message(message: EmailMessage) -> None:
    """Deliver one enquiry email using SMTP credentials from the environment."""
    status = smtp_config_status()
    if not status["configured"]:
        raise HTTPException(
            status_code=503,
            detail="Enquiry email service is unavailable. Please try again later.",
        )

    host = str(status["host"])
    port = int(status["port"])  # type: ignore[arg-type]
    username = _env("SMTP_USERNAME")
    password = _normalize_password(_env("SMTP_PASSWORD"))
    use_ssl = bool(status["use_ssl"])

    # Primary mode from env/port, then fallback to the alternate Gmail transport.
    attempts: list[tuple[int, bool]] = [(port, use_ssl)]
    fallback = (587, False) if use_ssl else (465, True)
    if fallback not in attempts and host.lower() in {"smtp.gmail.com", "smtp.googlemail.com"}:
        attempts.append(fallback)

    errors: list[str] = []
    for attempt_port, attempt_ssl in attempts:
        try:
            _attempt_send(
                host=host,
                port=attempt_port,
                username=username,
                password=password,
                message=message,
                use_ssl=attempt_ssl,
            )
            logger.info(
                "Enquiry email sent via %s:%s ssl=%s",
                host,
                attempt_port,
                attempt_ssl,
            )
            return
        except smtplib.SMTPAuthenticationError as error:
            logger.exception(
                "SMTP authentication failed for host=%s port=%s ssl=%s",
                host,
                attempt_port,
                attempt_ssl,
            )
            raise HTTPException(
                status_code=502,
                detail=(
                    "Email login failed. Check SMTP_USERNAME and SMTP_PASSWORD "
                    "(use a Gmail App Password, not your normal password)."
                ),
            ) from error
        except (OSError, smtplib.SMTPException) as error:
            label = f"{host}:{attempt_port}/ssl={attempt_ssl}: {error.__class__.__name__}: {error}"
            errors.append(label)
            logger.warning("SMTP send attempt failed: %s", label)

    logger.error("All SMTP send attempts failed: %s", " | ".join(errors))
    raise HTTPException(
        status_code=502,
        detail="We could not send your enquiry. Please try again later.",
    )


def send_with_dependency(
    message: EmailMessage,
    sender: Callable[[EmailMessage], None] | None = None,
) -> None:
    deliver = sender or send_enquiry_email_message
    deliver(message)
