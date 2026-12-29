import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode

import yt_dlp
from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, HttpUrl

APP_DIR = Path(__file__).resolve().parent
DOWNLOAD_DIR = Path(tempfile.gettempdir()) / "video-finder-downloads"
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
MAX_FILE_BYTES = 150 * 1024 * 1024

app = FastAPI(title="Video Finder", version="5.0")
app.mount("/static", StaticFiles(directory=str(APP_DIR)), name="static")

X_HOSTS = {"x.com", "www.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com"}
REDDIT_HOSTS = {"reddit.com", "www.reddit.com", "old.reddit.com", "redd.it", "www.redd.it"}
ALLOWED_HOSTS = X_HOSTS | REDDIT_HOSTS

class InspectRequest(BaseModel):
    url: HttpUrl

def validate_url(raw_url: str) -> str:
    p = urlparse(raw_url)
    host = (p.hostname or "").lower().rstrip(".")
    if p.scheme != "https" or host not in ALLOWED_HOSTS:
        raise HTTPException(400, "Use um link HTTPS público do X ou Reddit.")
    if p.username or p.password or not p.path or p.path == "/":
        raise HTTPException(400, "Cole o endereço completo de uma publicação pública.")
    return raw_url

def platform_for(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return "X (Twitter)" if host in X_HOSTS else "Reddit"

def safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name or "video")
    return cleaned[:90].strip("._") or "video"

def normalized_url(raw: str) -> str:
    p = urlparse(raw)
    # Remove somente parâmetros comuns de rastreamento; preserva identificadores da publicação.
    tracking = {"s", "t", "utm_source", "utm_medium", "utm_campaign", "ref_src"}
    query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k.lower() not in tracking]
    path = p.path.rstrip("/") or "/"
    return urlunparse((p.scheme, p.netloc.lower(), path, "", urlencode(query), ""))

def ydl_options(download=False, outtmpl=None, generic=False):
    opts = {
        "quiet": True, "no_warnings": True, "noplaylist": True,
        "socket_timeout": 18, "retries": 2, "fragment_retries": 2,
        "extractor_retries": 2, "file_access_retries": 1,
        "format": "best[ext=mp4]/best",
        "max_filesize": MAX_FILE_BYTES, "restrictfilenames": True,
        "cachedir": False, "continuedl": False, "ignoreerrors": False,
        "force_generic_extractor": generic,
    }
    if download:
        opts.update({"outtmpl": outtmpl, "overwrites": True, "concurrent_fragment_downloads": 2})
    else:
        opts["skip_download"] = True
    return opts

def extraction_attempts(url: str):
    candidates = []
    candidates.append(("Extrator automático", url, False))
    cleaned = normalized_url(url)
    if cleaned != url:
        candidates.append(("Link normalizado", cleaned, False))
    # Última tentativa: extrator genérico do yt-dlp. Não autentica nem contorna bloqueios.
    candidates.append(("Extrator genérico", cleaned, True))
    return candidates

def extract_with_fallbacks(url: str, download=False, outtmpl=None):
    attempts = []
    last_error = None
    for label, candidate, generic in extraction_attempts(url):
        try:
            with yt_dlp.YoutubeDL(ydl_options(download, outtmpl, generic)) as ydl:
                info = ydl.extract_info(candidate, download=download)
            if not info:
                raise ValueError("A plataforma não retornou informações.")
            if info.get("_type") in {"playlist", "multi_video"}:
                raise ValueError("Envie o link de uma publicação individual.")
            attempts.append({"name": label, "result": "success"})
            return info, attempts
        except Exception as exc:
            last_error = exc
            attempts.append({"name": label, "result": "failed", "reason": friendly_error(exc)})
    raise RuntimeError(f"{friendly_error(last_error or Exception())} | " +
                       " ; ".join(f"{a['name']}: {a['result']}" for a in attempts))

def preview_candidate(info):
    formats = info.get("formats") or []
    # Só entrega ao player URLs HTTP(S) que o extrator já retornou; não inventa endpoints.
    candidates = sorted(
        [f for f in formats if f.get("url") and f.get("protocol") in {"https", "http"} and
         (f.get("ext") == "mp4" or f.get("vcodec") not in (None, "none"))],
        key=lambda f: (f.get("height") or 0, f.get("tbr") or 0),
        reverse=True
    )
    if candidates:
        return candidates[0].get("url"), candidates[0].get("ext")
    direct = info.get("url")
    if direct and str(direct).startswith(("https://", "http://")):
        return direct, info.get("ext")
    return None, None

def friendly_error(exc):
    message = str(exc).lower()
    if "unsupported url" in message:
        return "Nenhuma estratégia reconheceu esse formato de link."
    if any(t in message for t in ("private", "login", "sign in", "authentication")):
        return "A publicação exige autenticação ou não é pública."
    if "429" in message or "too many requests" in message:
        return "A plataforma limitou temporariamente as consultas. Aguarde e tente novamente."
    if any(t in message for t in ("404", "not found", "deleted")):
        return "A publicação não foi encontrada ou foi removida."
    if any(t in message for t in ("max-filesize", "file is larger", "filesize")):
        return "O vídeo ultrapassa o limite de 150 MB."
    if any(t in message for t in ("timed out", "timeout", "connection reset")):
        return "A conexão demorou demais. Tente novamente mais tarde."
    return "Não foi possível extrair o vídeo com as estratégias disponíveis."

@app.get("/")
def home():
    return FileResponse(APP_DIR / "index.html")

@app.get("/api/health")
def health():
    return {"status":"ok","version":app.version,"platforms":["X","Reddit"],"max_file_mb":150,
            "strategies":["Extrator automático","Link normalizado","Extrator genérico"]}

@app.post("/api/inspect")
def inspect_video(body: InspectRequest):
    url = validate_url(str(body.url))
    try:
        info, attempts = extract_with_fallbacks(url)
        preview_url, preview_ext = preview_candidate(info)
        return {
            "ok": True, "title": info.get("title") or "Vídeo encontrado",
            "platform": platform_for(url), "duration": info.get("duration"),
            "thumbnail": info.get("thumbnail"), "filesize": info.get("filesize") or info.get("filesize_approx"),
            "preview_url": preview_url, "preview_ext": preview_ext,
            "preview_available": bool(preview_url), "attempts": attempts,
            "download_available": True
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, str(exc).split(" | ")[0])

@app.get("/api/download")
def download_video(url: str, background_tasks: BackgroundTasks):
    url = validate_url(url)
    # ID aleatório por requisição evita colisões em downloads simultâneos.
    temp_pattern = str(DOWNLOAD_DIR / (next(tempfile._get_candidate_names()) + "-%(id)s.%(ext)s"))
    try:
        info, attempts = extract_with_fallbacks(url, download=True, outtmpl=temp_pattern)
        with yt_dlp.YoutubeDL(ydl_options()) as ydl:
            expected = Path(ydl.prepare_filename(info))
        filepath = expected
        if not filepath.exists():
            matches = list(DOWNLOAD_DIR.glob(expected.stem.split("-")[-1] + ".*"))
            if matches:
                filepath = max(matches, key=lambda p: p.stat().st_mtime)
        if not filepath.is_file():
            raise ValueError("O arquivo final não foi encontrado.")
        if filepath.stat().st_size > MAX_FILE_BYTES:
            filepath.unlink(missing_ok=True)
            raise HTTPException(413, "O vídeo ultrapassa o limite de 150 MB.")
        filename = safe_filename(info.get("title") or "video") + filepath.suffix
        background_tasks.add_task(filepath.unlink, missing_ok=True)
        return FileResponse(filepath, media_type="application/octet-stream", filename=filename, background=background_tasks)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, friendly_error(exc))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
