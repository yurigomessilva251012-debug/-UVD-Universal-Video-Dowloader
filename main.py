import re
from urllib.parse import urlparse, urlunparse

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, HttpUrl
from pathlib import Path

app = FastAPI(title="Video Finder API")
ROOT = Path(__file__).parent
HEADERS = {"User-Agent": "VideoFinder/1.0 (public-link-checker)"}


class InspectRequest(BaseModel):
    url: HttpUrl


def normalize_reddit_url(raw_url: str) -> str:
    parsed = urlparse(raw_url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host not in {"reddit.com", "www.reddit.com", "old.reddit.com"}:
        raise HTTPException(status_code=400, detail="Envie um link público do reddit.com usando HTTPS.")
    # Remove query and fragment; Reddit's JSON endpoint is based on the post path.
    path = parsed.path.rstrip("/")
    if not path:
        raise HTTPException(status_code=400, detail="O link não parece ser uma publicação do Reddit.")
    return urlunparse(("https", "www.reddit.com", path + ".json", "", "raw_json=1", ""))


@app.get("/api/health")
def health():
    return {"status": "ok", "message": "Video Finder API online"}


@app.post("/api/inspect")
async def inspect_video(payload: InspectRequest):
    url = str(payload.url)
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()

    if parsed.scheme != "https":
        raise HTTPException(status_code=400, detail="Use um link HTTPS.")

    if host in {"reddit.com", "www.reddit.com", "old.reddit.com"}:
        json_url = normalize_reddit_url(url)
        try:
            async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=20) as client:
                response = await client.get(json_url)
                response.raise_for_status()
                listing = response.json()
        except (httpx.HTTPError, ValueError):
            raise HTTPException(status_code=502, detail="Não consegui consultar essa publicação. Ela pode estar indisponível ou o Reddit pode estar limitando consultas.")

        try:
            post = listing[0]["data"]["children"][0]["data"]
        except (KeyError, IndexError, TypeError):
            raise HTTPException(status_code=404, detail="Não encontrei uma publicação pública nesse link.")

        media = post.get("secure_media") or post.get("media") or {}
        reddit_video = (media.get("reddit_video") or {})
        video_url = reddit_video.get("fallback_url")
        if not video_url:
            crosspost = post.get("crosspost_parent_list") or []
            if crosspost:
                parent_media = crosspost[0].get("secure_media") or crosspost[0].get("media") or {}
                video_url = (parent_media.get("reddit_video") or {}).get("fallback_url")

        if not video_url:
            raise HTTPException(status_code=404, detail="A publicação não disponibiliza um arquivo de vídeo direto. Pode ser imagem, link externo ou conteúdo indisponível.")

        return {
            "platform": "Reddit",
            "title": post.get("title", "Vídeo do Reddit"),
            "is_video": True,
            "download_url": "/api/reddit/download?post=" + str(post.get("permalink", "")),
            "message": "Vídeo público encontrado. Use o botão de download."
        }

    path = parsed.path.lower()
    direct = path.endswith((".mp4", ".webm", ".mov", ".m4v"))
    return {
        "platform_host": host,
        "is_direct_video_file": direct,
        "can_offer_download": direct,
        "message": "Link direto de vídeo detectado." if direct else "Esta versão ainda não extrai vídeos desta plataforma."
    }


@app.get("/api/reddit/download")
async def download_reddit_video(post: str = Query(..., min_length=2, max_length=500)):
    # Accept only a Reddit post path, never an arbitrary URL (prevents SSRF).
    if not post.startswith("/") or "://" in post or ".." in post:
        raise HTTPException(status_code=400, detail="Caminho de publicação inválido.")
    json_url = normalize_reddit_url("https://www.reddit.com" + post)
    try:
        async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=25) as client:
            response = await client.get(json_url)
            response.raise_for_status()
            listing = response.json()
            data = listing[0]["data"]["children"][0]["data"]
            media = data.get("secure_media") or data.get("media") or {}
            video_url = (media.get("reddit_video") or {}).get("fallback_url")
            if not video_url:
                raise HTTPException(status_code=404, detail="Arquivo de vídeo não disponível.")
            video_response = await client.get(video_url)
            video_response.raise_for_status()
            content = video_response.content
    except HTTPException:
        raise
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        raise HTTPException(status_code=502, detail="Não foi possível obter o arquivo. Tente novamente mais tarde.")

    if len(content) > 150 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="O vídeo excede o limite de 150 MB desta versão.")
    return StreamingResponse(
        iter([content]),
        media_type="video/mp4",
        headers={"Content-Disposition": 'attachment; filename="reddit-video.mp4"'}
    )


@app.get("/")
def home():
    return FileResponse(ROOT / "index.html")
