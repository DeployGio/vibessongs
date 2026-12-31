"""Controlla i collegamenti senza pubblicare niente: YouTube, Motore-3D e, se c'e' la chiave, Buffer."""
import json
import os
from pathlib import Path

import requests

from . import tiktok
from .base import canale, config, segreto, youtube

ROOT_STORICO = Path(__file__).resolve().parent.parent / "data" / "storico.json"


def motore() -> str:
    base = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    testa = {"Authorization": "Bearer " + segreto("BLOX_TOKEN")}
    r = requests.get(f"{base}/repos/{config()['motore']}/contents/", headers=testa, timeout=60)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}: BLOX_TOKEN deve poter leggere (Contents) {config()['motore']}")
    return "si legge"


def buffer() -> str:
    if not os.environ.get("BUFFER_API_KEY", "").strip():
        return "chiave non ancora messa"
    return ", ".join(f"{c.get('service')}: {c.get('name')}" for c in tiktok.canali(tiktok.organizzazione())) or "nessun canale"


def etichetta() -> str:
    """Buffer accetta l'etichetta IA di TikTok? Con @skip il post viene solo controllato, mai creato."""
    if not os.environ.get("BUFFER_API_KEY", "").strip():
        return "chiave non ancora messa"
    tiktok._gql('mutation { createPost(input: {text: "x", channelId: "x", schedulingType: automatic, mode: shareNow, '
                + tiktok.etichetta_ia() + 'assets: [{video: {id: "x"}}]}) @skip(if: true) { __typename } }')
    return "accettata da Buffer (" + tiktok.etichetta_ia().strip(" ,") + ")"


def ultimo_tiktok() -> str:
    """Stato e link dell'ultimo video mandato su TikTok."""
    p = ROOT_STORICO
    ultimi = [v for v in json.loads(p.read_text(encoding="utf-8")) if v.get("tiktok")] if p.exists() else []
    return f"{ultimi[-1]['titolo']}: {tiktok.stato(ultimi[-1]['tiktok'])}" if ultimi else "nessun video"


if __name__ == "__main__":
    errori = 0
    for nome, prova in (("YouTube", lambda: canale(youtube())["snippet"]["title"]), ("Motore 3D", motore), ("Buffer", buffer),
                        ("Etichetta IA TikTok", etichetta), ("Ultimo TikTok", ultimo_tiktok)):
        try:
            print(f"OK {nome}: {prova()}")
        except (Exception, SystemExit) as e:
            errori += 1
            print(f"ERRORE {nome}: {e}")
    raise SystemExit(1 if errori else 0)
