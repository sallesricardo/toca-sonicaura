"""Prepara o estado inicial dos testes de ponta a ponta (e2e/).

Esvazia o banco e a pasta de músicas apontados pelas variáveis de ambiente e recria uma
biblioteca pequena e conhecida (6 faixas MP3 com tags). Com `--many N`, acrescenta N WAVs
mínimos em `extra/` (para testar a seleção de todas as faixas além da primeira página).

Só use com bancos/pastas de teste: tudo é apagado!
"""
import argparse
import os
import shutil
import subprocess
import wave

from sqlalchemy import text

from app.config import get_settings
from app.database import SessionLocal

TRACKS = [  # arquivo, título, artista, álbum, gênero, ano
    ("a1", "Hey Jude", "The Beatles", "Past Masters", "Rock", "1968"),
    ("a2", "Let It Be", "The Beatles", "Let It Be", "Rock", "1970"),
    ("a3", "Yesterday", "The Beatles", "Help", "Rock", "1965"),
    ("b1", "Halo", "Beyoncé", "I Am", "Pop", "2008"),
    ("b2", "Sweet Dreams", "Beyoncé", "I Am", "Pop", "2008"),
    ("c1", "Roxanne", "The Police", "Outlandos", "Rock", "1978"),
]


def reset_database() -> None:
    db = SessionLocal()
    try:
        for table in ("episode_listens", "podcast_episodes", "podcasts", "user_queues", "track_lyrics", "track_plays", "favorites", "playlist_tracks", "playlists", "trashed_items", "tracks", "albums", "artists", "audit_logs", "users"):
            db.execute(text(f"DELETE FROM {table}"))
        db.commit()
    finally:
        db.close()


def reset_files(settings) -> None:
    for d in (settings.MUSIC_DIR, settings.TRASH_DIR, settings.COVERS_DIR, settings.PODCASTS_DIR, settings.EXPORT_DIR):
        shutil.rmtree(d, ignore_errors=True)
    os.makedirs(settings.MUSIC_DIR, exist_ok=True)


def make_mp3(path: str, seconds: int, freq: int, **tags: str) -> None:
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={seconds}", "-c:a", "libmp3lame"]
    for k, v in tags.items():
        cmd += ["-metadata", f"{k}={v}"]
    subprocess.run([*cmd, path], check=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--many", type=int, default=0, help="WAVs extras para testar listas grandes")
    args = ap.parse_args()

    settings = get_settings()
    reset_database()
    reset_files(settings)
    for i, (f, title, artist, album, genre, year) in enumerate(TRACKS):
        make_mp3(
            os.path.join(settings.MUSIC_DIR, f"{f}.mp3"),
            seconds=30 + i * 5,
            freq=300 + i * 50,
            title=title, artist=artist, album=album, genre=genre, date=year,
        )
    if args.many:
        extra = os.path.join(settings.MUSIC_DIR, "extra")
        os.makedirs(extra, exist_ok=True)
        for i in range(args.many):
            with wave.open(os.path.join(extra, f"x{i:03d}.wav"), "w") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(8000)
                w.writeframes(b"\x00\x01" * 4000)
    print(f"seed ok: {len(TRACKS)} MP3 + {args.many} WAV em {settings.MUSIC_DIR}")


if __name__ == "__main__":
    main()
