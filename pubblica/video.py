"""Pubblica le schede coda/*.json. Ogni scheda:
{"video": "3d:video-123:consegna/nome.mp4", "copertina": "3d:video-123:consegna/nome.jpg", "titolo": "...", "descrizione": "...", "tag": ["..."],
 "lingua": "en" se la canzone non e' in italiano (facoltativo),
 "solo_tiktok": true per rimandare su TikTok un video gia' uscito su YouTube (facoltativo),
 "privacy": "private|unlisted|public", "ora": "AAAA-MM-GG HH:MM" (Zurigo, facoltativa; richiede privacy public)}
video e copertina stanno in Motore-3D (vedi prendi.py).
"""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from googleapiclient.http import MediaFileUpload
from PIL import Image

from . import tiktok
from .base import DATA, ROOT, canale, config, youtube
from .prendi import dividi, scarica

STORICO = DATA / "storico.json"
LAVORO = ROOT / "lavoro"


def storico() -> list:
    return json.loads(STORICO.read_text(encoding="utf-8")) if STORICO.exists() else []


def controlla(s: dict, cfg: dict, adesso: datetime | None = None) -> datetime | None:
    """Errori chiari prima di caricare qualcosa. Ritorna l'orario di uscita, se c'e'."""
    for k in ("video", "titolo"):
        if not str(s.get(k, "")).strip():
            raise ValueError(f"manca '{k}'")
    for k in ("video", "copertina"):
        if s.get(k):
            dividi(s[k])
    if len(s["titolo"]) > 100 or set("<>") & set(s["titolo"] + s.get("descrizione", "")):
        raise ValueError("titolo oltre 100 caratteri, oppure < > nel testo")
    if len(s.get("descrizione", "").encode()) > 5000:
        raise ValueError("descrizione oltre 5000 byte")
    privacy = s.get("privacy", cfg["video"]["privacy"])
    if privacy not in ("private", "unlisted", "public"):
        raise ValueError(f"privacy non valida: {privacy}")
    if not s.get("ora"):
        return None
    if privacy != "public":
        raise ValueError("con 'ora' serve privacy public")
    ora = datetime.strptime(s["ora"], "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo(cfg["video"]["fuso_orario"]))
    if ora <= (adesso or datetime.now(timezone.utc)):
        raise ValueError(f"l'ora {s['ora']} e' gia' passata")
    return ora


def corpo(s: dict, cfg: dict, ora: datetime | None) -> dict:
    stato = {"privacyStatus": s.get("privacy", cfg["video"]["privacy"]), "selfDeclaredMadeForKids": False,
             "containsSyntheticMedia": bool(s.get("contenuto_sintetico", False))}
    if ora:
        stato["privacyStatus"] = "private"  # YouTube lo rende pubblico da solo all'orario
        stato["publishAt"] = ora.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lingua = s.get("lingua", cfg["canale"]["lingua"])  # della canzone: it, en, fr...
    return {"snippet": {"title": s["titolo"].strip(), "description": s.get("descrizione", "").strip(),
                        "tags": s.get("tag", []), "categoryId": str(cfg["video"]["categoria_youtube"]),
                        "defaultLanguage": lingua, "defaultAudioLanguage": lingua}, "status": stato}


def copertina_jpg(src: Path) -> Path:
    """YouTube accetta al massimo 2 MB."""
    out = src.with_name(src.stem + "_yt.jpg")
    im = Image.open(src).convert("RGB")
    im.thumbnail((1920, 1920))
    for q in (92, 85, 75, 60):
        im.save(out, quality=q)
        if out.stat().st_size < 2_000_000:
            break
    return out


def metti_copertina(yt, vid: str, jpg: Path) -> bool:
    """Messa prima della fine dell'elaborazione viene ignorata: si aspetta, poi la si mette due volte."""
    fine = time.time() + 900
    while time.time() < fine:
        it = yt.videos().list(part="processingDetails", id=vid).execute().get("items", [])
        if it and it[0].get("processingDetails", {}).get("processingStatus") in ("succeeded", "failed", "terminated"):
            break
        time.sleep(20)
    ok = False
    for giro in range(2):
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(jpg), mimetype="image/jpeg")).execute()
            ok = True
        except Exception as e:
            print(f"Copertina non accettata: {str(e)[:300]}")
        if giro == 0:
            time.sleep(60)
    return ok


def rimanda_tiktok(s: dict, cfg: dict) -> None:
    """Solo TikTok: YouTube e la sua voce nello storico non si toccano, si aggiorna l'id del post."""
    lista = storico()
    voce = next((v for v in lista if v["video"] == s.get("video")), None)
    if not voce or voce["privacy"] != "public":
        raise ValueError("solo_tiktok: il video deve essere gia' uscito pubblico su YouTube")
    ora = controlla(s, cfg)
    video = scarica(s["video"], LAVORO)
    jpg = copertina_jpg(scarica(s["copertina"], LAVORO)) if s.get("copertina") else None
    nuovo = tiktok.manda(video, s["titolo"], s.get("tag", []), ora, jpg)
    voce["tiktok_prima"], voce["tiktok"] = voce.get("tiktok"), nuovo
    STORICO.write_text(json.dumps(lista, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Rimandato su TikTok: {nuovo}")
    print(f"TikTok, stato: {tiktok.stato(nuovo)}")


def rimetti_copertina(yt, s: dict) -> None:
    """Solo la copertina di un video gia' uscito (YouTube a volte la rifiuta: troppe in poco tempo, errore 429)."""
    lista = storico()
    voce = next((v for v in lista if v["video"] == s.get("video")), None)
    if not voce or not s.get("copertina"):
        raise ValueError("solo_copertina: servono un video gia' caricato e la copertina")
    if not metti_copertina(yt, voce["video_id"], copertina_jpg(scarica(s["copertina"], LAVORO))):
        raise ValueError("copertina ancora rifiutata")
    voce["copertina"] = True
    STORICO.write_text(json.dumps(lista, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Copertina messa: https://youtu.be/{voce['video_id']}")


def pubblica(yt, s: dict, cfg: dict) -> None:
    # il video e' la chiave: lo stesso file non parte mai due volte
    if any(v["video"] == s.get("video") for v in storico()):
        print(f"GIA' CARICATO: {s['video']}, salto")
        return
    ora = controlla(s, cfg)
    video = scarica(s["video"], LAVORO)
    jpg = copertina_jpg(scarica(s["copertina"], LAVORO)) if s.get("copertina") else None
    req = yt.videos().insert(part="snippet,status", body=corpo(s, cfg, ora),
                             media_body=MediaFileUpload(str(video), chunksize=-1, resumable=True, mimetype="video/mp4"))
    r = None
    while r is None:
        _, r = req.next_chunk()
    voce = {"video": s["video"], "titolo": s["titolo"], "video_id": r["id"],
            "privacy": s.get("privacy", cfg["video"]["privacy"]), "esce": ora.isoformat() if ora else None,
            "caricato": datetime.now(timezone.utc).isoformat(), "copertina": None}
    lista = storico() + [voce]
    DATA.mkdir(exist_ok=True)
    STORICO.write_text(json.dumps(lista, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")  # subito, prima della copertina
    print(f"Caricato: https://youtu.be/{r['id']}")
    if jpg:
        voce["copertina"] = metti_copertina(yt, r["id"], jpg)
    # TikTok solo per i video pubblici: li' una prova privata uscirebbe davvero
    if voce["privacy"] == "public" and s.get("tiktok", True):
        try:
            voce["tiktok"] = tiktok.manda(video, s["titolo"], s.get("tag", []), ora, jpg)
        except Exception as e:  # YouTube resta com'e'
            voce["tiktok"] = "errore"
            print(f"TikTok non riuscito: {e}")
    STORICO.write_text(json.dumps(lista, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    cfg = config()
    if not cfg["canale"]["id"]:
        raise SystemExit("Scrivi l'id del canale in config.yaml prima di pubblicare")
    schede = sorted((ROOT / "coda").glob("*.json"))
    if not schede:
        print("Coda vuota")
        return 0
    yt = youtube()
    canale(yt)
    errori = 0
    for f in schede:
        try:
            s = json.loads(f.read_text(encoding="utf-8"))
            if s.get("solo_copertina"):
                rimetti_copertina(yt, s)
                f.unlink()
                continue
            rimanda_tiktok(s, cfg) if s.get("solo_tiktok") else pubblica(yt, s, cfg)
            f.unlink()
        except Exception as e:  # una scheda sbagliata non blocca le altre e resta in coda
            errori += 1
            print(f"ERRORE {f.name}: {e}")
    return 1 if errori else 0


if __name__ == "__main__":
    sys.exit(main())
