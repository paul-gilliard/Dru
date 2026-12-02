"""Tokens JWT + templates pour confirmation email / mot de passe oublié."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from html import escape

import jwt
from flask import current_app

# Marque — thème clair (meilleure délivrabilité Gmail vs fond sombre)
_BRAND = 'Farmness'
_BG = '#F4F6F8'
_SURFACE = '#FFFFFF'
_BORDER = '#E2E6EC'
_TEXT = '#12151A'
_MUTED = '#5B6573'
_FAINT = '#8B95A5'
_ACCENT = '#0E7490'
_ACCENT_TEXT = '#FFFFFF'


def _public_base() -> str:
    return (os.environ.get('PUBLIC_BASE_URL') or '').rstrip('/')


def make_email_token(*, user_id: int, purpose: str, hours: int = 48) -> str:
    payload = {
        'uid': int(user_id),
        'purpose': purpose,
        'exp': datetime.now(timezone.utc) + timedelta(hours=hours),
    }
    return jwt.encode(payload, current_app.config['SECRET_KEY'], algorithm='HS256')


def parse_email_token(token: str, purpose: str) -> int:
    data = jwt.decode(token, current_app.config['SECRET_KEY'], algorithms=['HS256'])
    if data.get('purpose') != purpose:
        raise ValueError('Lien invalide')
    return int(data['uid'])


def confirm_email_url(token: str) -> str:
    base = _public_base()
    if not base:
        return f'farmness://auth/confirm?token={token}'
    return f'{base}/api/auth/confirm-email?token={token}'


def reset_password_url(token: str) -> str:
    base = _public_base()
    if not base:
        return f'farmness://auth/reset?token={token}'
    return f'{base}/api/auth/reset-password?token={token}'


def _wrap_html(
    *,
    title: str,
    preheader: str,
    eyebrow: str,
    heading: str,
    body_html: str,
    cta_label: str,
    cta_url: str,
    meta_line: str,
) -> str:
    """Template transactionnel table-based, mobile-first, clients Outlook-friendly."""
    safe_title = escape(title)
    safe_pre = escape(preheader)
    safe_eyebrow = escape(eyebrow)
    safe_heading = escape(heading)
    safe_cta = escape(cta_label)
    safe_url = escape(cta_url, quote=True)
    safe_url_display = escape(cta_url)
    safe_meta = escape(meta_line)

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1"/>
  <meta name="color-scheme" content="light"/>
  <meta name="supported-color-schemes" content="light"/>
  <title>{safe_title}</title>
  <!--[if mso]><style>body,table,td{{font-family:Arial,sans-serif !important;}}</style><![endif]-->
</head>
<body style="margin:0;padding:0;background:{_BG};color:{_TEXT};">
  <div style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent;mso-hide:all;">
    {safe_pre}
    {'&nbsp;&zwnj;' * 12}
  </div>
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
         style="background:{_BG};width:100%;">
    <tr>
      <td align="center" style="padding:28px 16px;">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
               style="max-width:560px;width:100%;">
          <tr>
            <td style="padding:0 4px 20px 4px;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                <tr>
                  <td style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
                             font-size:13px;font-weight:800;letter-spacing:3px;color:{_ACCENT};">
                    {_BRAND.upper()}
                  </td>
                  <td align="right" style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
                             font-size:12px;color:{_FAINT};">{safe_eyebrow}</td>
                </tr>
              </table>
            </td>
          </tr>
          <tr>
            <td style="background:{_SURFACE};border:1px solid {_BORDER};border-radius:16px;overflow:hidden;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                <tr>
                  <td style="height:4px;line-height:4px;font-size:0;background:{_ACCENT};">&nbsp;</td>
                </tr>
                <tr>
                  <td style="padding:32px 28px 8px 28px;
                             font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;">
                    <h1 style="margin:0 0 16px 0;font-size:24px;line-height:1.25;font-weight:800;color:{_TEXT};">
                      {safe_heading}
                    </h1>
                    {body_html}
                  </td>
                </tr>
                <tr>
                  <td align="center" style="padding:8px 28px 28px 28px;">
                    <table role="presentation" cellpadding="0" cellspacing="0" border="0" style="width:100%;">
                      <tr>
                        <td align="center" bgcolor="{_ACCENT}" style="border-radius:12px;background:{_ACCENT};">
                          <a href="{safe_url}"
                             style="display:inline-block;width:100%;box-sizing:border-box;padding:16px 24px;
                                    font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
                                    font-size:16px;font-weight:800;line-height:1.2;color:{_ACCENT_TEXT};
                                    text-decoration:none;text-align:center;">
                            {safe_cta}
                          </a>
                        </td>
                      </tr>
                    </table>
                  </td>
                </tr>
                <tr>
                  <td style="padding:0 28px 28px 28px;
                             font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
                             font-size:13px;line-height:1.5;color:{_MUTED};">
                    <p style="margin:0 0 10px 0;">{safe_meta}</p>
                    <p style="margin:0;word-break:break-all;font-size:12px;color:{_FAINT};">
                      Bouton bloqué ? Copie ce lien :<br/>
                      <a href="{safe_url}" style="color:{_ACCENT};text-decoration:underline;">{safe_url_display}</a>
                    </p>
                  </td>
                </tr>
              </table>
            </td>
          </tr>
          <tr>
            <td style="padding:24px 8px 0 8px;
                       font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
                       font-size:12px;line-height:1.55;color:{_FAINT};text-align:center;">
              Si tu n’es pas à l’origine de cette demande, ignore simplement cet email.<br/>
              {_BRAND} — entraînement, suivi &amp; coach
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def confirmation_email_content(display_name: str, token: str) -> tuple[str, str, str]:
    url = confirm_email_url(token)
    name = (display_name or '').strip() or 'toi'
    subject = f'Confirme ton email pour {_BRAND}'
    preheader = 'Un clic pour activer ton compte — lien valable 48 h.'
    text = (
        f'Bonjour {name},\n\n'
        f'Bienvenue sur {_BRAND}.\n'
        'Confirme ton adresse email pour activer ton compte :\n'
        f'{url}\n\n'
        'Ce lien est valable 48 heures.\n'
        'Si tu n’as pas créé de compte, ignore cet email.\n'
    )
    body = f"""
      <p style="margin:0 0 14px 0;font-size:16px;line-height:1.55;color:{_MUTED};">
        Bonjour <strong style="color:{_TEXT};">{escape(name)}</strong>,
      </p>
      <p style="margin:0 0 8px 0;font-size:16px;line-height:1.55;color:{_MUTED};">
        Bienvenue sur <strong style="color:{_TEXT};">{_BRAND}</strong>.
        Il ne reste qu’une étape : confirmer ton adresse email pour activer ton compte.
      </p>
    """
    html = _wrap_html(
        title=subject,
        preheader=preheader,
        eyebrow='Bienvenue',
        heading='Active ton compte',
        body_html=body,
        cta_label='Confirmer mon email',
        cta_url=url,
        meta_line='Ce lien expire dans 48 heures.',
    )
    return subject, text, html


def reset_password_email_content(display_name: str, token: str) -> tuple[str, str, str]:
    url = reset_password_url(token)
    name = (display_name or '').strip() or 'toi'
    subject = f'Réinitialise ton mot de passe {_BRAND}'
    preheader = 'Choisis un nouveau mot de passe — lien valable 2 h.'
    text = (
        f'Bonjour {name},\n\n'
        f'Tu as demandé à réinitialiser ton mot de passe {_BRAND}.\n'
        f'Ouvre ce lien (valable 2 heures) :\n{url}\n\n'
        'Si tu n’as rien demandé, ignore cet email — ton mot de passe reste inchangé.\n'
    )
    body = f"""
      <p style="margin:0 0 14px 0;font-size:16px;line-height:1.55;color:{_MUTED};">
        Bonjour <strong style="color:{_TEXT};">{escape(name)}</strong>,
      </p>
      <p style="margin:0 0 8px 0;font-size:16px;line-height:1.55;color:{_MUTED};">
        Une demande de réinitialisation de mot de passe a été faite pour ton compte {_BRAND}.
        Clique ci-dessous pour en choisir un nouveau.
      </p>
    """
    html = _wrap_html(
        title=subject,
        preheader=preheader,
        eyebrow='Sécurité',
        heading='Nouveau mot de passe',
        body_html=body,
        cta_label='Choisir un nouveau mot de passe',
        cta_url=url,
        meta_line='Ce lien expire dans 2 heures. Après expiration, redemande un lien depuis l’app.',
    )
    return subject, text, html
