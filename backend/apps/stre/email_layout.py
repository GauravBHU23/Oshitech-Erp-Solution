"""The one email layout for every Oshitech email (STRE + ERP), kept free of Django/FastAPI
imports so both backends use the exact same markup.

Only what people need, the way well-known services write transactional mail: who it is from,
what happened, the key value, the details, one button with a plain link fallback, where to get
help, and why they got it. No header badges, emoji or decorative gradients."""

import re
from html import escape

ACCENT = "#4f46e5"
FONT = "Segoe UI,Roboto,Helvetica,Arial,sans-serif"
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")


def plain_title(text):
    return _EMOJI.sub("", str(text)).strip()


def _rows(rows):
    out = []
    for i, (label, value) in enumerate(rows):
        border = "" if i == len(rows) - 1 else "border-bottom:1px solid #eef0f4;"
        out.append(
            f"<tr><td class='row-label' style='padding:10px 0;{border}font:400 13px/18px {FONT};color:#64748b;width:42%;vertical-align:top'>{escape(str(label))}</td>"
            f"<td class='row-value' style='padding:10px 0;{border}font:600 14px/20px {FONT};color:#0f172a;text-align:right;vertical-align:top'>{escape(str(value))}</td></tr>"
        )
    return "".join(out)


def layout(*, preheader, title, greeting, intro, highlight_label=None, highlight_value=None, rows=(), cta=None,
           note=None, custom_html="", brand="stre", site="https://oshitech.in", logo_src=""):
    erp = brand == "erp"
    site = site.rstrip("/")
    domain = site.split("://", 1)[-1]
    sender = "Oshitech Education ERP" if erp else "STRE Exam Cell, Oshitech"
    sub = "Education ERP" if erp else "Student Talent Recognition Exam"
    help_url = f"{site}/contact" if erp else f"{site}/stre/status"
    reason = ("You are receiving this because of activity on your Oshitech account."
              if erp else "You are receiving this because you registered for STRE.")
    title = plain_title(title)
    intro_text = " ".join(str(p) for p in intro) if isinstance(intro, (list, tuple)) else str(intro)

    highlight = ""
    if highlight_value not in (None, ""):
        highlight = (
            "<tr><td class='px' style='padding:4px 32px 8px'>"
            "<table role='presentation' width='100%' cellpadding='0' cellspacing='0' class='hlbox' style='background:#f5f7ff;border:1px solid #e0e7ff;border-radius:12px'>"
            f"<tr><td align='center' style='padding:16px'><div class='muted' style='font:600 12px/16px {FONT};color:#475569'>{escape(highlight_label or '')}</div>"
            f"<div class='hl' style='margin-top:4px;font:700 28px/34px {FONT};letter-spacing:.04em;color:#1e1b4b'>{escape(str(highlight_value))}</div></td></tr></table></td></tr>"
        )
    details = ""
    if rows:
        details = (
            "<tr><td class='px' style='padding:12px 32px 4px'>"
            f"<table role='presentation' width='100%' cellpadding='0' cellspacing='0'>{_rows(list(rows))}</table></td></tr>"
        )
    button = ""
    if cta:
        label, url = cta
        button = (
            "<tr><td class='px' style='padding:22px 32px 4px'>"
            "<table role='presentation' cellpadding='0' cellspacing='0' class='btn-wrap'><tr>"
            f"<td align='center' bgcolor='{ACCENT}' style='border-radius:10px;background:{ACCENT}'>"
            f"<a href='{escape(url)}' class='btn' style='display:inline-block;padding:13px 28px;font:600 15px/20px {FONT};color:#ffffff;text-decoration:none;border-radius:10px'>{escape(label)}</a>"
            "</td></tr></table>"
            f"<p class='muted' style='margin:12px 0 0;font:400 12px/18px {FONT};color:#64748b'>Button not working? Copy this link into your browser:<br>"
            f"<a href='{escape(url)}' style='color:{ACCENT};word-break:break-all'>{escape(url)}</a></p></td></tr>"
        )
    note_html = ""
    if note:
        items = "".join(f"<li style='margin:0 0 4px'>{escape(str(n))}</li>" for n in note)
        note_html = (
            "<tr><td class='px' style='padding:18px 32px 0'>"
            f"<div class='note' style='border-left:3px solid #f59e0b;padding:2px 0 2px 12px;font:400 13px/20px {FONT};color:#475569'>"
            f"<b class='note-title' style='color:#0f172a'>Please note</b><ul style='margin:6px 0 0;padding-left:18px'>{items}</ul></div></td></tr>"
        )
    logo = (f"<img src='{escape(logo_src)}' width='36' height='36' alt='' style='display:block;width:36px;height:36px;border:0;border-radius:50%'>"
            if logo_src else "")

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark"><meta name="supported-color-schemes" content="light dark">
<title>{escape(title)}</title>
<style>
  body{{margin:0;padding:0;background:#f4f5f8}}
  @media (max-width:620px){{
    .container{{width:100%!important;border-radius:0!important}}
    .px{{padding-left:20px!important;padding-right:20px!important}}
    .title{{font-size:21px!important;line-height:27px!important}}
    .row-label,.row-value{{display:block!important;width:100%!important;text-align:left!important}}
    .row-label{{padding-bottom:0!important;border-bottom:0!important}}
    .btn-wrap,.btn-wrap td{{width:100%!important}} .btn{{display:block!important;text-align:center!important}}
    .stack,.stack td{{display:block!important;width:100%!important;padding-right:0!important}}
    .ticket-photo{{margin-bottom:10px!important}}
  }}
  @media (prefers-color-scheme:dark){{
    body,.bg{{background:#0b1220!important}}
    .container{{background:#111c30!important}}
    .title,.row-value,.hl,.brand{{color:#f1f5f9!important}}
    .text,.row-label,.muted{{color:#cbd5e1!important}}
    .hlbox{{background:#1e1b4b!important;border-color:#3730a3!important}}
    .note{{color:#cbd5e1!important}} .note-title{{color:#f1f5f9!important}}
  }}
</style>
</head>
<body class="bg" style="margin:0;padding:0;background:#f4f5f8">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent">{escape(preheader)}&#8199;&#65279;&#847;&#8199;&#65279;&#847;</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" class="bg" style="background:#f4f5f8">
<tr><td align="center" style="padding:24px 12px">
  <table role="presentation" width="600" cellpadding="0" cellspacing="0" class="container" style="width:600px;max-width:600px;background:#ffffff;border:1px solid #e5e7eb;border-top:4px solid {ACCENT};border-radius:12px">
    <tr><td class="px" style="padding:22px 32px 0">
      <table role="presentation" cellpadding="0" cellspacing="0"><tr>
        {f'<td style="padding-right:10px;vertical-align:middle">{logo}</td>' if logo else ''}
        <td style="vertical-align:middle"><div class="brand" style="font:700 15px/19px {FONT};color:#0f172a">Oshitech</div><div class="muted" style="font:400 12px/16px {FONT};color:#64748b">{sub}</div></td>
      </tr></table>
    </td></tr>
    <tr><td class="px" style="padding:22px 32px 6px">
      <h1 class="title" style="margin:0;font:700 23px/30px {FONT};color:#0f172a">{escape(title)}</h1>
      <p class="text" style="margin:14px 0 0;font:400 15px/24px {FONT};color:#334155">{escape(greeting)}</p>
      <p class="text" style="margin:6px 0 10px;font:400 15px/24px {FONT};color:#334155">{escape(intro_text)}</p>
    </td></tr>
    {highlight}{custom_html}{details}{button}{note_html}
    <tr><td class="px" style="padding:26px 32px 24px">
      <p class="muted" style="margin:0;padding-top:16px;border-top:1px solid #eef0f4;font:400 13px/20px {FONT};color:#475569">Need help? Visit <a href="{escape(help_url)}" style="color:{ACCENT}">{escape(help_url.split('://', 1)[-1])}</a>.<br>&mdash; {sender}</p>
    </td></tr>
  </table>
  <p class="muted" style="margin:14px 0 0;font:400 11px/17px {FONT};color:#94a3b8">{reason} Never share codes or private links from this email.<br>Oshitech &middot; <a href="{escape(site)}" style="color:#94a3b8">{escape(domain)}</a></p>
</td></tr>
</table>
</body>
</html>"""
