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

app = FastAPI(title="Video Finder", version="6.0")
app.mount("/static", StaticFiles(directory=str(APP_DIR)), name="static")

# X mantém o fluxo de extração do projeto anterior; outras plataformas
# passam a ser reconhecidas pelo roteador de extratores do yt-dlp.
PLATFORM_HOSTS = {
    "X (Twitter)": {"x.com", "www.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com"},
    "Reddit": {"reddit.com", "www.reddit.com", "old.reddit.com", "redd.it", "www.redd.it", "v.redd.it"},
    "YouTube": {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtube-nocookie.com"},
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
        raise HTTPException(400, "Use um link HTTPS público de uma das plataformas suportadas.")
    if p.username or p.password or not p.path or p.path == "/":
        raise HTTPException(400, "Cole o endereço completo de uma publicação ou vídeo.")
    return raw_url

def normalized_url(raw: str) -> str:
    p = urlparse(raw)
    tracking = {"utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "ref_src"}
    query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k.lower() not in tracking]
    return urlunparse((p.scheme, p.netloc.lower(), p.path.rstrip("/") or "/", "", urlencode(query), ""))

def safe_filename(name: str) -> str:
    return (re.sub(r"[^A-Za-z0-9._-]+", "_", name or "video")[:90].strip("._") or "video")

def ydl_options(download=False, outtmpl=None, generic=False):
    opts = {
        "quiet": True, "no_warnings": True, "noplaylist": True,
        "socket_timeout": 20, "retries": 2, "fragment_retries": 2,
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

def friendly_error(exc) -> str:
    m = str(exc).lower()
    if "unsupported url" in m: return "Nenhum extrator reconheceu esse endereço."
    if any(x in m for x in ("private", "login", "sign in", "authentication")): return "O conteúdo exige autenticação ou não é público."
    if "429" in m or "too many requests" in m: return "A plataforma limitou temporariamente as consultas. Aguarde e tente novamente."
    if any(x in m for x in ("404", "not found", "deleted")): return "O vídeo não foi encontrado ou foi removido."
    if any(x in m for x in ("max-filesize", "file is larger", "filesize")): return "O arquivo ultrapassa o limite de 150 MB."
    if any(x in m for x in ("timed out", "timeout", "connection reset")): return "A conexão demorou demais. Tente novamente."
    return "Não foi possível obter o vídeo com as estratégias públicas disponíveis."

def strategies(url: str):
    clean = normalized_url(url)
    result = [("Extrator específico da plataforma (yt-dlp)", url, False)]
    if clean != url:
        result.append(("URL normalizada + extrator específico", clean, False))
    result.append(("Extrator genérico (fallback)", clean, True))
    return result

def extract_with_fallbacks(url: str, download=False, outtmpl=None):
    attempts, last = [], None
    for label, candidate, generic in strategies(url):
        try:
            with yt_dlp.YoutubeDL(ydl_options(download, outtmpl, generic)) as ydl:
                info = ydl.extract_info(candidate, download=download)
            if not info: raise ValueError("A plataforma não retornou informações.")
            if info.get("_type") in {"playlist", "multi_video"}:
                raise ValueError("Envie o link de um vídeo individual, não de uma playlist.")
            attempts.append({"name": label, "result": "success"})
            return info, attempts
        except Exception as exc:
            last = exc
            attempts.append({"name": label, "result": "failed", "reason": friendly_error(exc)})
    raise RuntimeError(friendly_error(last or Exception()))

def preview_url(info):
    formats = info.get("formats") or []
    candidates = [f for f in formats if f.get("url") and
                  f.get("protocol") in {"http", "https"} and
                  (f.get("ext") == "mp4" or f.get("vcodec") not in (None, "none"))]
    candidates.sort(key=lambda f: (f.get("height") or 0, f.get("tbr") or 0), reverse=True)
    if candidates: return candidates[0].get("url")
    direct = info.get("url")
    return direct if direct and direct.startswith(("http://", "https://")) else None

@app.get("/")
def home():
    return FileResponse(APP_DIR / "index.html")

@app.get("/api/health")
def health():
    return {"status": "ok", "version": app.version, "platforms": list(PLATFORM_HOSTS),
            "extractor_engine": "yt-dlp built-in extractors + URL-normalization + generic fallback",
            "max_file_mb": MAX_FILE_BYTES // (1024 * 1024)}

@app.post("/api/inspect")
def inspect_video(body: URLRequest):
    url = validate_url(str(body.url))
    try:
        info, attempts = extract_with_fallbacks(url)
        purl = preview_url(info)
        return {"ok": True, "title": info.get("title") or "Vídeo encontrado",
                "platform": platform_for(url), "duration": info.get("duration"),
                "thumbnail": info.get("thumbnail"), "preview_url": purl,
                "preview_available": bool(purl), "attempts": attempts,
                "download_available": True}
    except Exception as exc:
        raise HTTPException(422, friendly_error(exc))

@app.get("/api/download")
def download_video(url: str, background_tasks: BackgroundTasks):
    url = validate_url(url)
    token = next(tempfile._get_candidate_names())
    template = str(DOWNLOAD_DIR / (token + "-%(id)s.%(ext)s"))
    try:
        info, _ = extract_with_fallbacks(url, download=True, outtmpl=template)
        matches = list(DOWNLOAD_DIR.glob(token + "-*"))
        if not matches: raise ValueError("O arquivo final não foi gerado.")
        filepath = max(matches, key=lambda p: p.stat().st_mtime)
        if filepath.stat().st_size > MAX_FILE_BYTES:
            filepath.unlink(missing_ok=True)
            raise HTTPException(413, "O vídeo ultrapassa o limite de 150 MB.")
        background_tasks.add_task(filepath.unlink, missing_ok=True)
        return FileResponse(filepath, media_type="application/octet-stream",
                            filename=safe_filename(info.get("title")) + filepath.suffix,
                            background=background_tasks)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, friendly_error(exc))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
