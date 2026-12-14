"""
Kicktipp-Helfer: semi-automatic tip entry.

Since late Nov 2026 the Kicktipp login form carries a Cloudflare Turnstile
check meant to keep automated clients out, so src/kicktipp_submit.py can no
longer log in. We do not try to get around that. Instead the human stays in
the loop:

  1. The weekly report shows a "Tipp-Code" (this module, build_code()) and
     a link to the Tippabgabe page that carries it (tippabgabe_url()).
  2. The user copies it, logs in to kicktipp.de themselves and opens the
     Tippabgabe page.
  3. One click on the "Kicktipp-Helfer" bookmarklet
     (tools/kicktipp_helper/bookmarklet.js) fills the score inputs.
  4. The user checks the form and presses Kicktipp's own save button.

The bookmarklet never submits anything itself.

Code format
-----------
"KT1:" + base64url(UTF-8 JSON), JSON =
  {"md": <matchday or null>,
   "teams": [[token, ...], ...],          # per team: normalized names
   "tips": [[home_idx, away_idx, h, a], ...]}

Tokens are produced with kicktipp_submit._normalize_team_token over every
alias in config.KICKTIPP_TEAM_ALIASES that maps to the team (plus the
football-data name itself). The bookmarklet runs the same normalization on
the names it reads from each form row and fills a row only when BOTH teams
match one tip exactly -- an unmatched row is left untouched and marked red,
mirroring the "never guess" rule of the automatic submitter.

Base64 keeps e-mail clients from turning the apostrophe in "M'gladbach"
into a typographic quote or wrapping the line.

CLI
---
    python -m src.kicktipp_fill --install   # rebuild tools/kicktipp_helper/install.html
"""
import argparse
import base64
import html
import json
import os

import config
from src.kicktipp_submit import _normalize_team_token

CODE_PREFIX = "KT1:"

_HELPER_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "tools", "kicktipp_helper",
)
BOOKMARKLET_SRC = os.path.join(_HELPER_DIR, "bookmarklet.js")
INSTALL_PAGE = os.path.join(_HELPER_DIR, "install.html")


# --------------------------------------------------------------------------
# Tipp-Code
# --------------------------------------------------------------------------
def team_tokens(fd_name):
    """Sorted normalized names under which Kicktipp may render `fd_name`."""
    toks = {_normalize_team_token(fd_name)}
    for alias, target in config.KICKTIPP_TEAM_ALIASES.items():
        if target == fd_name:
            toks.add(_normalize_team_token(alias))
    toks.discard("")
    return sorted(toks)


def build_code(match_contexts, matchday=None):
    """Tipp-Code string for the report, or "" when there are no tips."""
    teams, index, tips = [], {}, []
    for m in match_contexts:
        pair = []
        for side in ("home_team", "away_team"):
            name = m[side]
            if name not in index:
                index[name] = len(teams)
                teams.append(team_tokens(name))
            pair.append(index[name])
        tips.append([pair[0], pair[1], int(m["tip_h"]), int(m["tip_a"])])
    if not tips:
        return ""
    payload = {
        "md": int(matchday) if matchday is not None else None,
        "teams": teams,
        "tips": tips,
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    b64 = base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii").rstrip("=")
    return CODE_PREFIX + b64


def tippabgabe_url(code):
    """Link to the community's Tippabgabe page with the code in the URL
    fragment. Browsers never send the fragment to the server; the
    bookmarklet reads it from location.hash, so on a phone no copy & paste
    is needed. "" when there is no code."""
    if not code:
        return ""
    return "{0}/{1}/tippabgabe#{2}".format(
        config.KICKTIPP_BASE, config.KICKTIPP_COMMUNITY, code
    )


def parse_code(code):
    """Inverse of build_code (used by tests and for debugging)."""
    code = code.strip()
    if not code.startswith(CODE_PREFIX):
        raise ValueError("not a Kicktipp-Helfer code")
    b64 = code[len(CODE_PREFIX):]
    b64 += "=" * (-len(b64) % 4)
    return json.loads(base64.urlsafe_b64decode(b64).decode("utf-8"))


# --------------------------------------------------------------------------
# Bookmarklet
# --------------------------------------------------------------------------
def bookmarklet_href(src_path=BOOKMARKLET_SRC):
    """javascript: URL built from the readable source file.

    Only full-line // comments are dropped and lines are joined with a
    newline-free space -- the source deliberately avoids constructs that a
    naive join would break (no trailing // comments, explicit semicolons).
    """
    with open(src_path, encoding="utf-8") as f:
        lines = []
        for line in f:
            s = line.strip()
            if not s or s.startswith("//"):
                continue
            lines.append(s)
    js = " ".join(lines)
    # Percent-encode only what browsers mangle in a bookmark URL.
    js = (js.replace("%", "%25").replace('"', "%22").replace("#", "%23")
            .replace("<", "%3C").replace(">", "%3E"))
    return "javascript:" + js


def build_install_page(src_path=BOOKMARKLET_SRC):
    href = html.escape(bookmarklet_href(src_path), quote=True)
    return _INSTALL_TEMPLATE.replace("__HREF__", href).replace(
        "__COMMUNITY__", html.escape(config.KICKTIPP_COMMUNITY)
    )


_INSTALL_TEMPLATE = """<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kicktipp-Helfer installieren</title>
<style>
  body { font: 16px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
         max-width: 640px; margin: 40px auto; padding: 0 20px; color: #1a202c; }
  .bm { display: inline-block; padding: 10px 18px; background: #185FA5; color: #fff;
        border-radius: 8px; text-decoration: none; font-weight: 600; cursor: grab; }
  ol li { margin-bottom: 8px; }
  code { background: #f1f3f5; padding: 1px 5px; border-radius: 4px; }
  .note { color: #5a6472; font-size: 14px; }
</style>
</head>
<body>
<h1>Kicktipp-Helfer</h1>
<p>Füllt die Tipps des Modells in das Kicktipp-Formular ein. Speichern musst du
selbst &ndash; der Helfer schickt nichts ab.</p>

<h2>Einmalig installieren</h2>
<p>Ziehe diesen Button in die Lesezeichenleiste:</p>
<p><a class="bm" href="__HREF__">Kicktipp-Helfer</a></p>
<p class="note">Falls Ziehen nicht geht (z.&nbsp;B. am Handy): Rechtsklick &rarr;
Link-Adresse kopieren, ein beliebiges Lesezeichen anlegen und dessen URL durch
den kopierten Text ersetzen.</p>

<h2>iPhone (Safari)</h2>
<p><b>Mit Safari am Mac und iCloud:</b> Liegt das Lesezeichen in der Favoritenleiste von
Safari am Mac, erscheint es automatisch auch auf dem iPhone (Einstellungen &rarr; dein
Name &rarr; iCloud &rarr; Safari muss an sein). Fertig.</p>
<p><b>Sonst, einmalig:</b></p>
<ol>
  <li>iPhone, Safari: irgendeine Seite öffnen, <b>Teilen</b> &rarr; <b>Zu Favoriten hinzufügen</b>,
      Name <b>Kicktipp-Helfer</b>.</li>
  <li>Mac: Rechtsklick auf den blauen Button oben &rarr; <b>Link-Adresse kopieren</b>
      (mit gleicher Apple-ID landet das per Universeller Zwischenablage auch auf dem iPhone;
      sonst die Adresse z.&nbsp;B. per Notiz an dich selbst schicken).</li>
  <li>iPhone, Safari: Lesezeichen-Symbol &rarr; <b>Favoriten</b> &rarr; <b>Bearbeiten</b> &rarr;
      <b>Kicktipp-Helfer</b> antippen, die Adresse löschen, den kopierten Text einfügen, <b>Fertig</b>.</li>
</ol>

<h2>Jede Woche</h2>
<ol>
  <li>Auf kicktipp.de eingeloggt sein (einmalig mit &bdquo;Angemeldet bleiben&ldquo;).</li>
  <li>Im Wochenbericht auf <b>Tippabgabe mit Tipps öffnen</b> tippen.</li>
  <li>Lesezeichen <b>Kicktipp-Helfer</b> öffnen &ndash; Mac: Lesezeichenleiste (<code>⌘⇧B</code>);
      iPhone: Adressleiste antippen, unter Favoriten antippen.
      <span style="background:#d4f7d4">grün</span> = eingetragen,
      <span style="background:#fde2e2">rot</span> = Spiel nicht zugeordnet, Feld unverändert.</li>
  <li>Prüfen und auf Kicktipps eigenen Button <b>Tipps speichern</b> tippen.</li>
</ol>
<p class="note">Ohne Button geht es auch: Tipp-Code (beginnt mit <code>KT1:</code>) aus dem Bericht
kopieren, <code>kicktipp.de/__COMMUNITY__/tippabgabe</code> öffnen, Lesezeichen anklicken.
Gesperrte Spiele (bereits angepfiffen) werden übersprungen. Bestehende Tipps werden mit dem
aktuellen Modell-Tipp überschrieben.</p>
</body>
</html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--install", action="store_true",
                    help="rebuild tools/kicktipp_helper/install.html")
    args = ap.parse_args(argv)
    if args.install:
        with open(INSTALL_PAGE, "w", encoding="utf-8") as f:
            f.write(build_install_page())
        print("wrote {0}".format(INSTALL_PAGE))
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
