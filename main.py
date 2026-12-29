import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, HttpUrl

APP_DIR = Path(__file__).resolve().parent
DOWNLOAD_DIR = Path(tempfile.gettempdir()) / "video-finder-downloads"
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
MAX_FILE_BYTES = 150 * 1024 * 1024

app = FastAPI(title="Video Finder", version="2.0")
app.mount("/static", StaticFiles(directory=str(APP_DIR)), name="static")

ALLOWED_HOSTS = {
    "x.com", "www.x.com", "twitter.com", "www.twitter.com",
    "reddit.com", "www.reddit.com", "old.reddit.com", "redd.it",
}

class InspectRequest(BaseModel):
    url: HttpUrl

def validate_url(raw_url: str) -> str:
    parsed = urlparse(raw_url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https":
        raise HTTPException(400, "Use um link HTTPS.")
    if host not in ALLOWED_HOSTS:
        raise HTTPException(400, "Nesta versão, somente X (Twitter) e Reddit estão disponíveis.")
    if parsed.username or parsed.password:
        raise HTTPException(400, "Link inválido.")
    return raw_url

def platform_for(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return "X (Twitter)" if host in {"x.com", "www.x.com", "twitter.com", "www.twitter.com"} else "Reddit"

def safe_filename(name: str) -> str:
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name or "video")
    return name[:90].strip("._") or "video"

def ydl_options(download=False, outtmpl=None):
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 20,
        "retries": 1,
        "extractor_retries": 1,
        "format": "best[ext=mp4]/best",
        "max_filesize": MAX_FILE_BYTES,
        "restrictfilenames": True,
        "cachedir": False,
    }
    if download:
        opts.update({
            "outtmpl": outtmpl,
            "overwrites": True,
            "continuedl": False,
        })
    else:
        opts["skip_download"] = True
    return opts

@app.get("/")
def home():
    return FileResponse(APP_DIR / "index.html")

@app.get("/api/health")
def health():
    return {"status": "ok", "message": "Video Finder online", "platforms": ["X", "Reddit"]}

@app.post("/api/inspect")
def inspect_video(body: InspectRequest):
    url = validate_url(str(body.url))
    try:
        with yt_dlp.YoutubeDL(ydl_options()) as ydl:
            info = ydl.extract_info(url, download=False)
        if not info:
            raise ValueError("A plataforma não retornou informações do vídeo.")
        return {
            "ok": True,
            "title": info.get("title") or "Vídeo encontrado",
            "platform": platform_for(url),
            "duration": info.get("duration"),
            "thumbnail": info.get("thumbnail"),
            "download_available": True,
        }
    except Exception as exc:
        message = str(exc)
        if "Unsupported URL" in message:
            message = "Esse formato de link não é reconhecido. Copie o endereço da publicação."
        elif "Private" in message or "login" in message.lower() or "Sign in" in message:
            message = "A publicação exige acesso ou login e não pode ser processada nesta versão."
        elif "HTTP Error 429" in message or "Too Many Requests" in message:
            message = "A plataforma limitou temporariamente as consultas. Tente novamente mais tarde."
        else:
            message = "Não foi possível obter o vídeo. Ele pode estar indisponível ou a plataforma pode estar limitando consultas."
        raise HTTPException(422, message)

@app.get("/api/download")
def download_video(url: str):
    url = validate_url(url)
    temp_pattern = str(DOWNLOAD_DIR / "%(id)s.%(ext)s")
    try:
        with yt_dlp.YoutubeDL(ydl_options(download=True, outtmpl=temp_pattern)) as ydl:
            info = ydl.extract_info(url, download=True)
            filepath = Path(ydl.prepare_filename(info))
        if not filepath.exists():
            candidates = sorted(DOWNLOAD_DIR.glob(f"{safe_filename(info.get('id', ''))}.*"), key=lambda p: p.stat().st_mtime, reverse=True)
            if candidates:
                filepath = candidates[0]
        if not filepath.exists():
            raise ValueError("O arquivo não foi gerado.")
        if filepath.stat().st_size > MAX_FILE_BYTES:
            filepath.unlink(missing_ok=True)
            raise HTTPException(413, "O vídeo ultrapassa o limite de 150 MB.")
        filename = safe_filename(info.get("title") or "video") + filepath.suffix
        return FileResponse(
            filepath,
            media_type="application/octet-stream",
            filename=filename,
            background=None,
        )
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "Não foi possível baixar este vídeo. Verifique se a publicação é pública e tente novamente.")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
