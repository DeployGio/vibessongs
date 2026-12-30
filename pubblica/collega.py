"""Collega il canale: `link` scrive l'indirizzo da aprire, `scambia` trasforma il codice in token cifrato."""
import os
import sys
from urllib.parse import parse_qs, unquote, urlencode, urlparse

import requests

from .base import ROOT, SCOPES, TOKEN, canale, cifra, client_id, config, segreto, youtube

REDIRECT = "http://localhost:8080"


def link(id_app: str) -> str:
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
        "client_id": id_app, "redirect_uri": REDIRECT, "response_type": "code",
        "scope": " ".join(SCOPES), "access_type": "offline", "prompt": "consent select_account"})


def riepilogo(testo: str) -> None:
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(testo + "\n")


def estrai_codice(testo: str) -> str:
    testo = testo.strip()
    if "code=" in testo:
        return parse_qs(urlparse(testo if "://" in testo else "http://x/?" + testo.split("?", 1)[-1]).query)["code"][0]
    return unquote(testo)


def scambia() -> None:
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
        "client_id": client_id(), "client_secret": segreto("YT_CLIENT_SECRET"),
        "code": estrai_codice(segreto("AUTH_CODE")), "grant_type": "authorization_code", "redirect_uri": REDIRECT})
    risposta = r.json()
    if r.status_code != 200 or not risposta.get("refresh_token"):
        raise SystemExit(f"Google ha risposto: {risposta.get('error', 'nessun refresh token')} "
                         f"{risposta.get('error_description', '')}. Se dice invalid_grant, il codice e' scaduto: riapri il link.")
    c = canale(youtube(risposta["refresh_token"]))  # prima si controlla il canale, poi si salva
    if not config()["canale"]["id"]:  # la prima volta il repo si blocca su questo canale
        f = ROOT / "config.yaml"
        f.write_text(f.read_text(encoding="utf-8").replace('  id: ""', f'  id: "{c["id"]}"', 1), encoding="utf-8")
    TOKEN.parent.mkdir(exist_ok=True)
    TOKEN.write_text(cifra(risposta["refresh_token"]))
    esito = f"Collegato: {c['snippet']['title']} ({c['id']}), {c['statistics'].get('subscriberCount', '?')} iscritti"
    print(esito)
    riepilogo(esito)


if __name__ == "__main__":
    if sys.argv[1] == "link":
        segreto("YT_CLIENT_SECRET")  # meglio scoprire subito se manca
        url = link(client_id())
        print(url)
        riepilogo(f"[Apri questo link e scegli il canale vibessongs]({url})")
    elif sys.argv[1] == "scambia":
        scambia()
    else:
        c = canale(youtube())
        print(f"Collegamento a posto: {c['snippet']['title']} ({c['id']})")
