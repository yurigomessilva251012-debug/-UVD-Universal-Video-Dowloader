# Video Finder — primeira versão

## O que esta versão faz
- Serve a interface web.
- Oferece endpoint de saúde em `/api/health`.
- Verifica se o link HTTPS parece ser um arquivo direto `.mp4`, `.webm`, `.mov` ou `.m4v`.
- Não contorna login, privacidade, DRM ou proteções de plataformas.
- Ainda não extrai vídeos de páginas do Instagram, Reddit, YouTube etc.

## Deploy gratuito de teste no Render
- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`

O serviço gratuito pode dormir após 15 minutos sem tráfego e levar cerca de um minuto para acordar.
