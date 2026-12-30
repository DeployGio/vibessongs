"""Prende video e copertina da Motore-3D (privato), dove li consegna il PC: ramo video-<numero>, cartella consegna/.
Come in Story-Time si scrive "3d:<ramo>:<percorso>". Serve BLOX_TOKEN (Contents: lettura su Motore-3D). Massimo 100 MB per file."""
import os
import re
from pathlib import Path
from urllib.parse import quote

import requests

from .base import config, segreto

FORMA = re.compile(r"^3d:(?P<ramo>[\w./-]+):(?P<percorso>[\w. /-]+)$")


def dividi(rif: str) -> tuple[str, str]:
    m = FORMA.match(rif or "")
    if not m or ".." in rif:
        raise ValueError(f"'{rif}' non valido: si scrive 3d:ramo:percorso, es. 3d:video-123:consegna/nome.mp4")
    return m["ramo"], m["percorso"]


def scarica(rif: str, dove: Path) -> Path:
    ramo, percorso = dividi(rif)
    base = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    url = f"{base}/repos/{config()["motore"]}/contents/{quote(percorso)}"
    testa = {"Authorization": "Bearer " + segreto("BLOX_TOKEN"), "Accept": "application/vnd.github.raw+json"}
    dove.mkdir(exist_ok=True)
    out = dove / Path(percorso).name
    with requests.get(url, headers=testa, params={"ref": ramo}, stream=True, timeout=120) as r:
        if r.status_code != 200:
            raise RuntimeError(f"'{rif}' non si scarica (HTTP {r.status_code}): controlla ramo, percorso e BLOX_TOKEN")
        atteso = int(r.headers.get("Content-Length") or 0) if not r.headers.get("Content-Encoding") else 0
        with out.open("wb") as f:
            for pezzo in r.iter_content(1 << 20):
                f.write(pezzo)
    if not out.stat().st_size or (atteso and out.stat().st_size != atteso):
        raise RuntimeError(f"'{rif}' scaricato a meta'")
    return out
