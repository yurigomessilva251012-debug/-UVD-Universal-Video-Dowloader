"""Video Finder 7.2 - multi-strategy public video extraction."""
from __future__ import annotations

import logging
import os
import re
import tempfile
import time
import uuid
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import yt_dlp
from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, HttpUrl

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(tempfile.gettempdir()) / "video-finder"
DOWNLOAD_DIR = DATA_DIR / "downloads"
PREVIEW_DIR = DATA_DIR / "previews"
for folder in (DOWNLOAD_DIR, PREVIEW_DIR):
    folder.mkdir(parents=True, exist_ok=True)

MAX_FILE_MB = max(25, min(int(os.getenv("MAX_FILE_MB", "750")), 2048))
MAX_FILE_BYTES = MAX_FILE_MB * 1024 * 1024
REQUEST_TIMEOUT = max(10, min(int(os.getenv("EXTRACT_TIMEOUT", "45")), 120))
PREVIEW_TTL_SECONDS = 30 * 60

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("video-finder")

app = FastAPI(title="Video Finder", version="7.2")
app.mount("/static", StaticFiles(directory=str(APP_DIR)), name="static")

PLATFORM_HOSTS = {
    "X (Twitter)": {"x.com", "www.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com"},
    "Reddit": {"reddit.com", "www.reddit.com", "old.reddit.com", "redd.it", "www.redd.it", "v.redd.it"},
    "YouTube": {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtu.be", "youtube-nocookie.com", "www.youtube-nocookie.com"},
    "TikTok": {"tiktok.com", "www.tiktok.com", "vm.tiktok.com", "vt.tiktok.com"},
    "Instagram": {"instagram.com", "www.instagram.com", "instagr.am"},
    "Facebook": {"facebook.com", "www.facebook.com", "m.facebook.com", "fb.watch"},
    "Vimeo": {"vimeo.com", "www.vimeo.com", "player.vimeo.com"},
    "Twitch": {"twitch.tv", "www.twitch.tv", "clips.twitch.tv"},
    "Dailymotion": {"dailymotion.com", "www.dailymotion.com", "dai.ly"},
    "Rumble": {"rumble.com", "www.rumble.com"},
    "Streamable": {"streamable.com", "www.streamable.com"},
    "Pinterest": {"pinterest.com", "www.pinterest.com", "pin.it"},
}
ALLOWED_HOSTS = set().union(*PLATFORM_HOSTS.values())

# Try adaptive streams first, then progressively broader compatible choices.
DOWNLOAD_FORMATS = [
    ("Vídeo + áudio separados ou combinados", "bv*+ba/b"),
    ("Melhor formato único disponível", "best"),
    ("MP4 preferencial", "best[ext=mp4]/best"),
    ("Fallback de formato", "worst/best"),
]


class URLRequest(BaseModel):
    url: HttpUrl


def platform_for(url: str) -> str:
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    for name, hosts in PLATFORM_HOSTS.items():
        if host in hosts:
            return name
    return "Plataforma compatível"


def validate_url(raw_url: str) -> str:
    p = urlparse(raw_url)
    host = (p.hostname or "").lower().rstrip(".")
    if p.scheme != "https" or host not in ALLOWED_HOSTS:
        raise HTTPException(400, "Use um link HTTPS público de uma plataforma suportada.")
    if p.username or p.password or not p.path or p.path == "/":
        raise HTTPException(400, "Cole o endereço completo de uma publicação ou vídeo.")
    return raw_url


def normalized_url(raw: str) -> str:
    p = urlparse(raw)
    tracking = {"utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "ref_src", "ref", "si"}
    query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k.lower() not in tracking]
    return urlunparse((p.scheme, p.netloc.lower(), p.path.rstrip("/") or "/", "", urlencode(query), ""))


def safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name or "video")[:90].strip("._")
    return cleaned or "video"


def ydl_options(outtmpl=None, generic=False, download=False, format_selector=None):
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": REQUEST_TIMEOUT,
        "retries": 5,
        "fragment_retries": 8,
        "extractor_retries": 4,
        "file_access_retries": 3,
        "cachedir": False,
        "continuedl": True,
        "ignoreerrors": False,
        "force_generic_extractor": generic,
        "max_filesize": MAX_FILE_BYTES,
        "restrictfilenames": True,
    }
    if format_selector:
        opts["format"] = format_selector
    if download:
        opts.update({"outtmpl": outtmpl, "overwrites": True, "concurrent_fragment_downloads": 4,
                     "merge_output_format": "mp4"})
    else:
        opts["skip_download"] = True
    return opts


def friendly_error(exc) -> str:
    m = str(exc).lower()
    if "unsupported url" in m or "no suitable extractor" in m:
        return "O yt-dlp não reconheceu este endereço. O suporte depende do extrator disponível para a plataforma."
    if any(x in m for x in ("private", "login", "sign in", "authentication", "members-only", "subscriber")):
        return "O conteúdo exige autenticação ou não está disponível publicamente."
    if "403" in m or "forbidden" in m:
        return "A plataforma recusou a solicitação (HTTP 403). O link pode exigir acesso ou a plataforma pode estar bloqueando o servidor."
    if "429" in m or "too many requests" in m:
        return "A plataforma respondeu HTTP 429 e limitou temporariamente as consultas. Aguarde antes de tentar novamente."
    if "vídeo individual" in m or "playlist" in m or "multi_video" in m:
        return "Envie o link de um vídeo individual, não de uma playlist."
    if any(x in m for x in ("ffmpeg", "ffprobe")):
        return "Este formato precisa do FFmpeg para combinar áudio e vídeo. Verifique se o FFmpeg está instalado no servidor."
    if any(x in m for x in ("404", "not found", "deleted", "does not exist")):
        return "O vídeo não foi encontrado ou foi removido."
    if any(x in m for x in ("max-filesize", "file is larger", "filesize")):
        return f"O vídeo ultrapassa o limite configurado de {MAX_FILE_MB} MB."
    if any(x in m for x in ("timed out", "timeout", "connection reset")):
        return "A conexão demorou demais. Tente novamente mais tarde."
    if " drm" in m or "widevine" in m:
        return "O vídeo usa proteção DRM e não pode ser processado por este serviço."
    return "A extração falhou. Consulte o diagnóstico técnico para identificar o motivo."


def strategies(url: str):
    clean = normalized_url(url)
    result = [("Extrator específico da plataforma", url, False)]
    if clean != url:
        result.append(("URL normalizada + extrator específico", clean, False))
    # Generic extractor is a last resort; it is not a bypass for platform restrictions.
    result.append(("Extrator genérico (fallback)", clean, True))
    return result


def extract_with_fallbacks(url: str, download=False, outtmpl=None):
    attempts = []
    last = None
    selectors = DOWNLOAD_FORMATS if download else [("Inspeção de metadados e formatos", None)]
    for label, candidate, generic in strategies(url):
        for fmt_label, selector in selectors:
            started = time.monotonic()
            try:
                with yt_dlp.YoutubeDL(ydl_options(outtmpl, generic, download, selector)) as ydl:
                    info = ydl.extract_info(candidate, download=download)
                if not info:
                    raise ValueError("A plataforma não retornou informações.")
                if info.get("_type") in {"playlist", "multi_video"}:
                    raise ValueError("Envie o link de um vídeo individual, não de uma playlist.")
                attempts.append({"strategy": label, "format": fmt_label, "result": "success",
                                 "duration_seconds": round(time.monotonic() - started, 2)})
                return info, attempts
            except Exception as exc:
                last = exc
                attempts.append({"strategy": label, "format": fmt_label, "result": "failed",
                                 "reason": friendly_error(exc), "technical_reason": str(exc)[:240],
                                 "duration_seconds": round(time.monotonic() - started, 2)})
                logger.warning("Extraction failed: platform=%s strategy=%s format=%s error=%s",
                               platform_for(url), label, fmt_label, str(exc)[:300])
    raise ExtractionFailure(friendly_error(last or Exception()), attempts)


class ExtractionFailure(Exception):
    def __init__(self, message, attempts):
        super().__init__(message)
        self.attempts = attempts


def preview_format_summary(info):
    formats = info.get("formats") or []
    usable = []
    for f in formats:
        if f.get("url"):
            usable.append({"format_id": f.get("format_id"), "ext": f.get("ext"),
                           "height": f.get("height"), "width": f.get("width"),
                           "vcodec": f.get("vcodec"), "acodec": f.get("acodec"),
                           "protocol": f.get("protocol"), "filesize": f.get("filesize")})
    return usable[:60]


def cleanup_old_previews():
    cutoff = time.time() - PREVIEW_TTL_SECONDS
    for file in PREVIEW_DIR.glob("*"):
        try:
            if file.is_file() and file.stat().st_mtime < cutoff:
                file.unlink(missing_ok=True)
        except OSError:
            pass


def download_to_temp(url: str, folder: Path):
    token = uuid.uuid4().hex
    template = str(folder / (token + "-%(id)s.%(ext)s"))
    info, attempts = extract_with_fallbacks(url, download=True, outtmpl=template)
    matches = list(folder.glob(token + "-*"))
    if not matches:
        raise RuntimeError("O extrator não gerou um arquivo final.")
    filepath = max(matches, key=lambda p: p.stat().st_mtime)
    if filepath.stat().st_size > MAX_FILE_BYTES:
        filepath.unlink(missing_ok=True)
        raise HTTPException(413, f"O vídeo ultrapassa o limite de {MAX_FILE_MB} MB.")
    return info, filepath, attempts


@app.get("/")
def home():
    return FileResponse(APP_DIR / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "version": app.version, "yt_dlp_version": yt_dlp.version.__version__,
            "platforms": list(PLATFORM_HOSTS), "max_file_mb": MAX_FILE_MB,
            "timeout_seconds": REQUEST_TIMEOUT, "download_format_strategies": [x[0] for x in DOWNLOAD_FORMATS]}


@app.post("/api/inspect")
def inspect_video(body: URLRequest):
    url = validate_url(str(body.url))
    try:
        info, attempts = extract_with_fallbacks(url)
        return {"ok": True, "title": info.get("title") or "Vídeo encontrado",
                "platform": platform_for(url), "duration": info.get("duration"),
                "thumbnail": info.get("thumbnail"), "filesize": info.get("filesize") or info.get("filesize_approx"),
                "formats": preview_format_summary(info), "attempts": attempts, "download_available": True}
    except ExtractionFailure as exc:
        raise HTTPException(422, {"message": str(exc), "attempts": exc.attempts})
    except Exception as exc:
        raise HTTPException(422, {"message": friendly_error(exc), "attempts": []})


@app.get("/api/preview")
def preview_video(url: str, background_tasks: BackgroundTasks):
    url = validate_url(url)
    cleanup_old_previews()
    try:
        info, filepath, _ = download_to_temp(url, PREVIEW_DIR)
        background_tasks.add_task(filepath.unlink, missing_ok=True)
        return FileResponse(filepath, media_type="video/mp4" if filepath.suffix.lower() == ".mp4" else "application/octet-stream",
                            filename=safe_filename(info.get("title")) + filepath.suffix, background=background_tasks)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, friendly_error(exc))


@app.get("/api/download")
def download_video(url: str, background_tasks: BackgroundTasks):
    url = validate_url(url)
    try:
        info, filepath, _ = download_to_temp(url, DOWNLOAD_DIR)
        background_tasks.add_task(filepath.unlink, missing_ok=True)
        return FileResponse(filepath, media_type="application/octet-stream",
                            filename=safe_filename(info.get("title")) + filepath.suffix, background=background_tasks)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, friendly_error(exc))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
