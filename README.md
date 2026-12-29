# Video Finder 5.0 — Ultimate Engine

## O que mudou
- Sequência de estratégias de extração: extrator automático, URL normalizada e extrator genérico do yt-dlp.
- A tela mostra as etapas de análise e uma prévia HTML5 quando o extrator retorna um URL HTTP(S) reproduzível.
- Diagnóstico claro quando as tentativas falham.
- Mantém FastAPI, yt-dlp, X e Reddit e limite de 150 MB.

## Render
Build: `pip install -r requirements.txt`
Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`

## Limitações e segurança
As estratégias são tentativas legítimas usando os extratores públicos do yt-dlp; não fazem bypass de login, cookies, DRM, paywalls ou conteúdo privado. A URL normalizada só remove parâmetros comuns de rastreamento. O player depende de CORS e de o navegador conseguir reproduzir o formato. Testes sequenciais podem aumentar o tempo de análise. Compatibilidade total não pode ser garantida.
