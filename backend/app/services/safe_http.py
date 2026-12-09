"""Download de URLs informadas por pessoas (feeds e áudios de podcast) sem abrir o servidor para a rede interna.

Cada endereço (inclusive os de redirecionamento, que seguimos à mão) precisa ser http(s) e resolver só para
IPs públicos, a menos que PODCASTS_ALLOW_PRIVATE_HOSTS esteja ligado. Limite conhecido: a checagem resolve o
nome antes de conectar, então um DNS malicioso que mude de resposta entre as duas etapas ainda passaria.
"""
import ipaddress
import socket
from contextlib import contextmanager
from typing import Iterator, Optional
from urllib.parse import urljoin, urlsplit

import httpx2 as httpx

from app.config import get_settings
from app.services.errors import Invalid

MAX_REDIRECTS = 5
USER_AGENT = "TocaSonicAura/0.1 (+podcasts)"


class TooLarge(Exception):
    """A resposta passou do limite de tamanho."""


def check_url(url: str) -> None:
    """Levanta `Invalid` se a URL não for http(s) ou apontar para um endereço local/privado."""
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise Invalid("Informe uma URL que comece com http:// ou https://.")
    if parts.username or parts.password:
        raise Invalid("URLs com usuário e senha não são aceitas.")
    if get_settings().PODCASTS_ALLOW_PRIVATE_HOSTS:
        return
    try:
        port = parts.port or (443 if parts.scheme == "https" else 80)
        infos = socket.getaddrinfo(parts.hostname, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, ValueError):
        raise Invalid(f"Não consegui encontrar o endereço {parts.hostname}.")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if not ip.is_global:
            raise Invalid("Endereços locais ou de rede privada não são permitidos.")


def make_client() -> httpx.Client:
    """Cliente HTTP (sem seguir redirecionamentos sozinho). Os testes trocam esta função."""
    return httpx.Client(
        follow_redirects=False,
        timeout=httpx.Timeout(20.0, read=30.0),
        headers={"User-Agent": USER_AGENT},
    )


@contextmanager
def open_stream(url: str, headers: Optional[dict] = None) -> Iterator[httpx.Response]:
    """GET em streaming; redirecionamentos são seguidos um a um, validando cada endereço."""
    with make_client() as client:
        current = url.strip()
        response: Optional[httpx.Response] = None
        for _ in range(MAX_REDIRECTS + 1):
            check_url(current)
            response = client.send(client.build_request("GET", current, headers=headers), stream=True)
            location = response.headers.get("location")
            if response.is_redirect and location:
                response.close()
                current = urljoin(current, location)
                response = None
                continue
            break
        if response is None:
            raise Invalid("Redirecionamentos demais.")
        try:
            yield response
        finally:
            response.close()


def read_limited(response: httpx.Response, max_bytes: int) -> bytes:
    """Corpo inteiro da resposta, recusando se passar de `max_bytes`."""
    declared = response.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > max_bytes:
        raise TooLarge()
    data = bytearray()
    for chunk in response.iter_bytes():
        data += chunk
        if len(data) > max_bytes:
            raise TooLarge()
    return bytes(data)
