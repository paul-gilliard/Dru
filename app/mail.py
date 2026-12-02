"""Envoi d’emails transactionnels via Resend (confirmation, reset MDP)."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Optional

RESEND_API = 'https://api.resend.com/emails'


def resend_configured() -> bool:
    return bool((os.environ.get('RESEND_API_KEY') or '').strip())


def resend_from_address() -> str:
    explicit = (os.environ.get('RESEND_FROM') or '').strip()
    if explicit:
        return explicit
    return 'Farmness <noreply@icaria-norma.com>'


def send_email(*, to: str, subject: str, text: str, html: Optional[str] = None) -> dict:
    """Envoie un email. Lève ValueError si Resend n’est pas configuré / échoue."""
    api_key = (os.environ.get('RESEND_API_KEY') or '').strip()
    if not api_key:
        raise ValueError('RESEND_API_KEY manquant — emails désactivés')

    payload: dict = {
        'from': resend_from_address(),
        'to': [to],
        'subject': subject,
        'text': text,
        # Tags utiles dans le dashboard Resend
        'tags': [{'name': 'app', 'value': 'farmness'}, {'name': 'type', 'value': 'transactional'}],
    }
    reply_to = (os.environ.get('RESEND_REPLY_TO') or '').strip()
    if reply_to:
        payload['reply_to'] = reply_to
    if html:
        payload['html'] = html

    # Resend exige un User-Agent — sans lui → 403 error 1010 (emails jamais partis).
    req = urllib.request.Request(
        RESEND_API,
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
            'User-Agent': 'Farmness-Backend/1.0 (+https://farmness.app)',
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode('utf-8')
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode('utf-8', errors='replace')[:400]
        raise ValueError(f'Envoi email échoué ({exc.code}): {detail}') from exc
    except urllib.error.URLError as exc:
        raise ValueError(f'Envoi email impossible: {exc.reason}') from exc
