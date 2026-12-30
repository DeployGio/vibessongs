"""Configurazione, token cifrato e accesso a YouTube."""
import base64
import hashlib
import os
from pathlib import Path

import yaml
from cryptography.fernet import Fernet
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TOKEN = DATA / "yt_token.enc"
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",  # leggere, modificare e togliere i propri video
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]


def config() -> dict:
    return yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))


def segreto(nome: str) -> str:
    v = os.environ.get(nome, "").strip()
    if not v:
        raise SystemExit(f"Manca {nome}: aggiungilo in Settings > Secrets and variables > Actions")
    return v


def client_id() -> str:
    """YT_CLIENT_ID del repo se c'e', altrimenti quello di config.yaml. Deve essere della stessa app di YT_CLIENT_SECRET."""
    v = os.environ.get("YT_CLIENT_ID", "").strip() or config()["google"]["client_id"]
    if not v:
        raise SystemExit("Manca l'id dell'app Google: scrivilo in config.yaml > google > client_id")
    return v


def _fernet() -> Fernet:
    key = hashlib.sha256(("vibessongs:" + segreto("YT_CLIENT_SECRET")).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def cifra(token: str) -> str:
    return _fernet().encrypt(token.encode()).decode()


def youtube(refresh_token: str | None = None):
    if not refresh_token:
        if not TOKEN.exists():
            raise SystemExit("YouTube non collegato: esegui il workflow 'Collega YouTube'")
        refresh_token = _fernet().decrypt(TOKEN.read_text().strip().encode()).decode()
    cred = Credentials(token=None, refresh_token=refresh_token, client_id=client_id(),
                       client_secret=segreto("YT_CLIENT_SECRET"),
                       token_uri="https://oauth2.googleapis.com/token", scopes=SCOPES)
    return build("youtube", "v3", credentials=cred, cache_discovery=False)


def canale(yt) -> dict:
    """Il canale collegato. Si ferma se non e' quello scritto in config.yaml."""
    items = yt.channels().list(part="snippet,statistics", mine=True).execute().get("items", [])
    if not items:
        raise SystemExit("L'account scelto non ha un canale YouTube")
    c = items[0]
    atteso = config()["canale"]["id"]
    if atteso and c["id"] != atteso:
        raise SystemExit(f"Canale sbagliato: collegato '{c['snippet']['title']}' ({c['id']}), atteso {atteso}")
    return c
