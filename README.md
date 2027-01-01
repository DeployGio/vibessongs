# vibessongs (video animati sulle canzoni)

Questo repo pubblica i video su YouTube e TikTok (via Buffer). Codice ripreso da Kuya.
E' pubblico: qui non si mettono mai mp4, canzoni, copertine o chiavi. I video finiti stanno in un ramo di Motore-3D (privato).

## Pubblicare un video
Si aggiunge `coda/<nome>.json` su main:

```json
{"video": "3d:vibessongs-nome:pronto/nome.mp4", "copertina": "3d:vibessongs-nome:pronto/nome.jpg", "titolo": "...",
 "descrizione": "...", "tag": ["..."], "lingua": "it", "privacy": "public", "ora": "2027-01-05 18:00"}
```

- `ora` e' di Zurigo e facoltativa. Senza `privacy` il video resta privato.
- Lo stesso file non viene mai caricato due volte (`data/storico.json`). Una scheda con un errore resta in `coda/`.
- Canzoni: un video esce solo quando lo dice Gio. Stickman motivazionali: uno al giorno in automatico alle 16 (Gio 1/1/2027), schede `stick-AAAAMMGG`, solo su YouTube: sempre `"tiktok": false`.

## Collegamento
- L'id dell'app Google sta in `config.yaml`. Secret: `YT_CLIENT_SECRET`, `BLOX_TOKEN` (lettura di Motore-3D), `BUFFER_API_KEY`.
- Workflow **Collega YouTube**: con la casella vuota da' il link di Google, con l'indirizzo `localhost:8080/?code=...` collega il canale.
- Workflow **Controlla collegamenti**: prova tutto senza pubblicare.
- `docs/` e' la pagina info con la privacy (GitHub Pages: main, /docs). Non rinominare il repo: il link e' registrato su Google.
