"""Geração de áudio de teste com ffmpeg."""
import shutil
import subprocess

import pytest

HAS_FFMPEG = shutil.which("ffmpeg") is not None
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="precisa do ffmpeg")

CODECS = {
    "mp3": ["-c:a", "libmp3lame"],
    "flac": ["-c:a", "flac"],
    "m4a": ["-c:a", "aac"],
    "ogg": ["-c:a", "libvorbis"],
    "wav": ["-c:a", "pcm_s16le"],
}


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)


def make_audio(path: str, seconds: int = 2, freq: int = 440, cover: str = "", **tags: str) -> None:
    """Cria um arquivo de áudio (formato pela extensão) com tags e, opcionalmente, capa embutida."""
    fmt = path.rsplit(".", 1)[1]
    args = ["-f", "lavfi", "-i", f"sine=frequency={freq}:duration={seconds}"]
    if cover:
        args += ["-i", cover, "-map", "0:a", "-map", "1:v", "-c:v", "copy"]
        if fmt in ("flac", "m4a"):
            args += ["-disposition:v", "attached_pic"]
        if fmt == "mp3":
            args += ["-id3v2_version", "3"]
    args += CODECS[fmt]
    if fmt != "wav":  # no WAV o ffmpeg grava RIFF INFO, que o mutagen não lê: usamos ID3 abaixo
        for k, v in tags.items():
            args += ["-metadata", f"{k}={v}"]
    ffmpeg(*args, path)
    if fmt == "wav" and tags:
        from mutagen.id3 import TALB, TCON, TIT2, TPE1
        from mutagen.wave import WAVE

        frames = {"title": TIT2, "artist": TPE1, "album": TALB, "genre": TCON}
        audio = WAVE(path)
        audio.add_tags()
        for k, v in tags.items():
            audio.tags.add(frames[k](encoding=3, text=[v]))
        audio.save()


def make_jpeg(path: str, color: str = "red") -> None:
    ffmpeg("-f", "lavfi", "-i", f"color=c={color}:s=64x64", "-frames:v", "1", path)
