import os
import re
import shutil
import tempfile
import uuid
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp
from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, HttpUrl

APP_DIR = Path(__file__).resolve().parent
DOWNLOAD_ROOT = Path(tempfile.gettempdir()) / "video-finder-downloads"
DOWNLOAD_ROOT.mkdir(parents=True, exist_ok=True)
MAX_FILE_BYTES = 150 * 1024 * 1024

app = FastAPI(title="Video Finder", version="4.0")
app.mount("/static", StaticFiles(directory=str(APP_DIR)), name="static")

X_HOSTS = {"x.com", "www.x.com", "twitter.com", "www.twitter.com"}
REDDIT_HOSTS = {"reddit.com", "www.reddit.com", "old.reddit.com", "redd.it", "www.redd.it"}
ALLOWED_HOSTS = X_HOSTS | REDDIT_HOSTS


class InspectRequest(BaseModel):
    url: HttpUrl


def validate_url(raw_url: str) -> str:
    parsed = urlparse(raw_url)
    host = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme != "https":
        raise HTTPException(400, "Use um link HTTPS.")
    if host not in ALLOWED_HOSTS:
        raise HTTPException(400, "Esta versão aceita links públicos do X e Reddit.")
    if parsed.username or parsed.password:
        raise HTTPException(400, "Link inválido.")
    if not parsed.path or parsed.path == "/":
        raise HTTPException(400, "Cole o endereço de uma publicação, não apenas a página inicial.")
    return raw_url


def platform_for(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return "X (Twitter)" if host in X_HOSTS else "Reddit"


def safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name or "video")
    return cleaned[:90].strip("._") or "video"


def ydl_options(download=False, outtmpl=None):
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 25,
        "retries": 2,
        "fragment_retries": 2,
        "extractor_retries": 2,
        "file_access_retries": 1,
        "format": "best[ext=mp4]/best",
        "max_filesize": MAX_FILE_BYTES,
        "restrictfilenames": True,
        "cachedir": False,
        "continuedl": False,
        "ignoreerrors": False,
    }
    if download:
        opts.update({"outtmpl": outtmpl, "overwrites": True, "concurrent_fragment_downloads": 2})
    else:
        opts["skip_download"] = True
    return opts


def friendly_error(exc: Exception) -> str:
    message = str(exc).lower()
    if "unsupported url" in message:
        return "Esse formato de link não foi reconhecido. Copie o endereço direto da publicação."
    if any(term in message for term in ("private", "login", "sign in", "authentication")):
        return "A publicação exige acesso ou autenticação. Este site só processa conteúdo público."
    if "429" in message or "too many requests" in message:
        return "A plataforma limitou temporariamente as consultas. Aguarde um pouco e tente novamente."
    if any(term in message for term in ("404", "not found", "deleted")):
        return "A publicação não foi encontrada. Ela pode ter sido removida ou o link pode estar incompleto."
    if any(term in message for term in ("max-filesize", "file is larger", "filesize")):
        return "O arquivo ultrapassa o limite de 150 MB."
    if any(term in message for term in ("timed out", "timeout", "connection reset", "network is unreachable")):
        return "A conexão falhou ou demorou demais. Confira sua internet e tente novamente."
    return "Não foi possível obter o vídeo. Ele pode estar indisponível, restrito ou temporariamente incompatível com a plataforma."


def safe_http_url(value):
    if not isinstance(value, str):
        return None
    parsed = urlparse(value)
    return value if parsed.scheme == "https" and parsed.netloc else None


@app.get("/")
def home():
    return FileResponse(APP_DIR / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "version": app.version, "message": "Video Finder online", "platforms": ["X", "Reddit"], "max_file_mb": 150}


@app.post("/api/inspect")
def inspect_video(body: InspectRequest):
    url = validate_url(str(body.url))
    try:
        with yt_dlp.YoutubeDL(ydl_options()) as ydl:
            info = ydl.extract_info(url, download=False)
        if not info:
            raise ValueError("A plataforma não retornou informações.")
        if info.get("_type") in {"playlist", "multi_video"}:
            raise ValueError("Envie o link de uma publicação individual.")
        # A prévia direta só é oferecida quando o extrator fornece uma URL HTTPS utilizável.
        preview_url = safe_http_url(info.get("url"))
        formats = info.get("requested_formats") or info.get("formats") or []
        if not preview_url and formats:
            candidate = next((f.get("url") for f in formats if f.get("vcodec") != "none" and safe_http_url(f.get("url"))), None)
            preview_url = safe_http_url(candidate)
        return {
            "ok": True,
            "title": info.get("title") or "Vídeo encontrado",
            "platform": platform_for(url),
            "duration": info.get("duration"),
            "thumbnail": safe_http_url(info.get("thumbnail")),
            "filesize": info.get("filesize") or info.get("filesize_approx"),
            "preview_url": preview_url,
            "preview_available": bool(preview_url),
            "download_available": True,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, friendly_error(exc))


@app.get("/api/download")
def download_video(url: str, background_tasks: BackgroundTasks):
    url = validate_url(url)
    job_dir = DOWNLOAD_ROOT / uuid.uuid4().hex
    job_dir.mkdir(parents=True, exist_ok=False)
    temp_pattern = str(job_dir / "%(id)s.%(ext)s")
    try:
        with yt_dlp.YoutubeDL(ydl_options(download=True, outtmpl=temp_pattern)) as ydl:
            info = ydl.extract_info(url, download=True)
            if not info or info.get("_type") in {"playlist", "multi_video"}:
                raise ValueError("Link não representa um vídeo individual.")
            filepath = Path(ydl.prepare_filename(info))
        if not filepath.exists():
            candidates = list(job_dir.iterdir())
            if candidates:
                filepath = candidates[0]
        if not filepath.exists() or not filepath.is_file():
            raise ValueError("O arquivo não foi gerado.")
        if filepath.stat().st_size > MAX_FILE_BYTES:
            raise HTTPException(413, "O vídeo ultrapassa o limite de 150 MB.")
        filename = safe_filename(info.get("title") or "video") + filepath.suffix
        background_tasks.add_task(shutil.rmtree, job_dir, ignore_errors=True)
        return FileResponse(filepath, media_type="application/octet-stream", filename=filename, background=background_tasks)
    except HTTPException:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise
    except Exception as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise HTTPException(422, friendly_error(exc))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
