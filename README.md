# Video Finder 6.0

## Plataformas incluídas
X (Twitter), Reddit, YouTube, TikTok, Instagram, Facebook, Vimeo, Twitch, Dailymotion, Rumble, Streamable e Pinterest.

O X mantém o mesmo fluxo-base de extração do projeto anterior. As outras plataformas são encaminhadas ao extrator correspondente da biblioteca yt-dlp.

## Motor de extração
Não foram adicionados 100 scripts independentes artificiais. O yt-dlp já possui muitos extratores específicos e os atualiza com frequência. O Video Finder usa o extrator automático, tenta uma URL normalizada quando útil e usa o extrator genérico como fallback.

## Render
Build: `pip install -r requirements.txt`
Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`

## Limites
Somente links HTTPS públicos nos domínios listados. Não há bypass de login, cookies de terceiros, DRM, paywalls ou conteúdo privado. A prévia depende de URL reproduzível e das regras CORS da plataforma. Limite de arquivo: 150 MB. Não há garantia de funcionamento com todos os links.
