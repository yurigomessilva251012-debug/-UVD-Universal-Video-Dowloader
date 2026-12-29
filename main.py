from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, HttpUrl
from urllib.parse import urlparse
from pathlib import Path

app = FastAPI(title="Video Finder API")
ROOT = Path(__file__).parent

class InspectRequest(BaseModel):
    url: HttpUrl

@app.get("/api/health")
def health():
    return {"status": "ok", "message": "Video Finder API online"}

@app.post("/api/inspect")
def inspect_video(payload: InspectRequest):
    url = str(payload.url)
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise HTTPException(status_code=400, detail="Use um link HTTPS.")
    path = parsed.path.lower()
    direct = path.endswith((".mp4", ".webm", ".mov", ".m4v"))
    return {
        "platform_host": parsed.hostname,
        "is_direct_video_file": direct,
        "can_offer_download": direct,
        "message": (
            "Link direto de arquivo de vídeo detectado."
            if direct else
            "É uma página de plataforma. Esta versão inicial não extrai vídeos de páginas."
        )
    }

@app.get("/")
def home():
    return FileResponse(ROOT / "index.html")
