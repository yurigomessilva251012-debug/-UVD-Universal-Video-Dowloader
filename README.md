# Video Finder 7.2 — Multi-Strategy Engine

Projeto baseado nos arquivos 7.0 enviados. Esta versão melhora a inspeção de metadados e a seleção de formatos, adiciona diagnóstico estruturado e inclui testes automatizados offline.

## Melhorias
- Inspeção sem obrigar o formato MP4: a plataforma pode informar formatos HLS, DASH, HTTP e combinações de áudio/vídeo.
- Download tenta primeiro `bv*+ba/b`, depois `best`, MP4 preferencial e um fallback final.
- Mais tentativas de rede e fragmentos, com timeout configurável.
- Diagnóstico de cada estratégia e formato tentado.
- 12 grupos de plataformas: X, Reddit, YouTube, TikTok, Instagram, Facebook, Vimeo, Twitch, Dailymotion, Rumble, Streamable e Pinterest.
- `apt.txt` solicita FFmpeg no ambiente Render para mesclar faixas separadas.
- Testes automatizados não fazem downloads reais nem acessam as plataformas.

## Deploy no Render
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Mantenha `main.py`, `index.html`, `requirements.txt`, `apt.txt` e `README.md` na raiz do repositório.

Variáveis opcionais:
- `MAX_FILE_MB=750` (limite máximo configurável: 2048 MB)
- `EXTRACT_TIMEOUT=45`
- `LOG_LEVEL=INFO`

## Testes
Execute `pytest -q`. A suíte é offline e valida regras, domínios, normalização, diagnóstico e fallback de formatos com yt-dlp simulado. Ela não prova que um link real de Rumble, Reddit, X ou outra plataforma será aceito.

## Limites reais
A extração depende do suporte atual do yt-dlp e das respostas de cada plataforma. HTTP 403/429, login, conteúdo privado/removido, DRM, restrições regionais e alterações nos sites podem impedir um download. O projeto não tenta contornar autenticação, DRM, paywalls ou controles de acesso. Não existe garantia técnica de compatibilidade com todos os vídeos.
