"""
Email parser — accepts raw .eml content or plain text and extracts subject + body.
Handles multipart MIME emails, strips headers, and normalises the text.
No third-party dependencies — uses Python stdlib `email` module only.
"""

import email
import re
from email import policy
from email.parser import BytesParser, Parser
from typing import Dict, Optional


def parse_raw_email(raw: str) -> Dict[str, str]:
    """
    Parse a raw email string (RFC 822 / .eml format).

    Returns a dict with:
        subject: str
        body:    str   (plain text, decoded and normalised)
        from_:   str
        date:    str
    """
    # Try to parse as a proper MIME message first
    try:
        msg = Parser(policy=policy.default).parsestr(raw)
        return _extract_from_message(msg)
    except Exception:
        pass

    # Fallback — treat it as pure plain text, extract subject from first line if
    # it looks like "Subject: ..."
    return _parse_plain_text(raw)


def parse_bytes_email(raw_bytes: bytes) -> Dict[str, str]:
    """Parse raw email bytes (e.g. from an uploaded .eml file)."""
    try:
        msg = BytesParser(policy=policy.default).parsebytes(raw_bytes)
        return _extract_from_message(msg)
    except Exception:
        text = raw_bytes.decode("utf-8", errors="replace")
        return _parse_plain_text(text)


def parse_plain_text(subject: str, body: str) -> Dict[str, str]:
    """
    Convenience wrapper when subject + body are already separated
    (e.g. from the API request body).
    """
    return {
        "subject": _normalise(subject),
        "body": _normalise(body),
        "from_": "",
        "date": "",
    }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _extract_from_message(msg) -> Dict[str, str]:
    """Pull subject, body, from, date out of an email.message.Message object."""
    subject = str(msg.get("subject", "")).strip()
    from_   = str(msg.get("from", "")).strip()
    date    = str(msg.get("date", "")).strip()

    body = _get_text_body(msg)

    return {
        "subject": _normalise(subject),
        "body":    _normalise(body),
        "from_":   from_,
        "date":    date,
    }


def _get_text_body(msg) -> str:
    """
    Walk a MIME message and return the best plain-text body.
    Prefers text/plain parts; falls back to stripping HTML tags from text/html.
    """
    plain_parts = []
    html_parts  = []

    if msg.is_multipart():
        for part in msg.walk():
            ct = part.get_content_type()
            cd = str(part.get("Content-Disposition", ""))
            # Skip attachments
            if "attachment" in cd:
                continue
            if ct == "text/plain":
                plain_parts.append(_decode_part(part))
            elif ct == "text/html":
                html_parts.append(_decode_part(part))
    else:
        ct = msg.get_content_type()
        if ct == "text/plain":
            plain_parts.append(_decode_part(msg))
        elif ct == "text/html":
            html_parts.append(_decode_part(msg))

    if plain_parts:
        return "\n".join(plain_parts)
    if html_parts:
        # Strip HTML tags for a rough plain-text version
        combined = "\n".join(html_parts)
        return _strip_html(combined)
    return ""


def _decode_part(part) -> str:
    """Decode a single MIME part to a string, handling charset."""
    try:
        payload = part.get_payload(decode=True)
        if payload is None:
            return ""
        charset = part.get_content_charset() or "utf-8"
        return payload.decode(charset, errors="replace")
    except Exception:
        return str(part.get_payload() or "")


def _strip_html(html: str) -> str:
    """Very lightweight HTML tag stripper."""
    # Remove script/style blocks
    html = re.sub(r'<(script|style)[^>]*>.*?</(script|style)>', '', html,
                  flags=re.IGNORECASE | re.DOTALL)
    # Replace block tags with newlines
    html = re.sub(r'<(br|p|div|tr|li)[^>]*>', '\n', html, flags=re.IGNORECASE)
    # Remove remaining tags
    html = re.sub(r'<[^>]+>', '', html)
    # Decode common HTML entities
    html = html.replace('&nbsp;', ' ').replace('&amp;', '&') \
               .replace('&lt;', '<').replace('&gt;', '>') \
               .replace('&quot;', '"').replace('&#39;', "'")
    return html


def _parse_plain_text(text: str) -> Dict[str, str]:
    """
    Treat raw text as a plain email.
    If the first line looks like 'Subject: ...', extract it.
    """
    lines = text.strip().splitlines()
    subject = ""
    body_start = 0

    for i, line in enumerate(lines):
        m = re.match(r'^Subject\s*:\s*(.+)', line, re.IGNORECASE)
        if m:
            subject = m.group(1).strip()
            body_start = i + 1
            break

    body = "\n".join(lines[body_start:])

    return {
        "subject": _normalise(subject),
        "body":    _normalise(body),
        "from_":   "",
        "date":    "",
    }


def _normalise(text: str) -> str:
    """Collapse excessive whitespace, strip leading/trailing space."""
    text = re.sub(r'\r\n', '\n', text)
    text = re.sub(r'[ \t]+', ' ', text)
    return text.strip()
