"""Salva su main i file indicati: python -m pubblica.salva "messaggio" percorso [percorso...]"""
import subprocess
import sys
import time

from .base import ROOT


def git(*a: str) -> int:
    return subprocess.run(["git", "-c", "user.name=canale-bot", "-c", "user.email=canale-bot@users.noreply.github.com", *a],
                          cwd=ROOT).returncode


def main(messaggio: str, *percorsi: str) -> int:
    percorsi = [p for p in percorsi if (ROOT / p).exists()]
    if git("add", "-A", *percorsi):
        return 1
    if git("diff", "--cached", "--quiet") == 0:
        print("Niente da salvare")
        return 0
    if git("commit", "-qm", messaggio):
        return 1
    for i in range(1, 5):
        if git("pull", "-q", "--rebase", "origin", "main") == 0 and git("push", "-q", "origin", "HEAD:main") == 0:
            return 0
        time.sleep(i * 5)
    return 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
