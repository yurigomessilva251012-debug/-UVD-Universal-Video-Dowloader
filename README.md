# Video Finder 7.0 — Ultimate Engine

## Mudanças
- Mantém as 12 plataformas da 6.0 e o roteamento de extratores do yt-dlp.
- Tenta mais de uma seleção de formato: MP4 preferencial e combinação de melhor vídeo/áudio.
- Mais tentativas de rede e timeout configurável.
- Limite de tamanho configurável: `MAX_FILE_MB` (padrão 500 MB, máximo 2048 MB).
- Endpoint de prévia no backend: prepara um arquivo temporário e o reproduz no player.
- Diagnóstico de tentativas com duração e motivo técnico.
- `yt-dlp[default]` para instalar dependências padrão opcionais da biblioteca.

## Render
Build command: `pip install -r requirements.txt`
Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`

Opcional em Environment:
- `MAX_FILE_MB=500`
- `EXTRACT_TIMEOUT=35`
- `LOG_LEVEL=INFO`

## Observações
A prévia prepara o vídeo no servidor antes da reprodução; não é streaming instantâneo. Arquivos temporários são removidos após a resposta ou em limpeza periódica de previews antigos. O Render pode ter limites próprios de memória, disco e tempo de requisição.
Não há bypass de autenticação, DRM, paywall ou conteúdo privado. Não é possível garantir compatibilidade com todos os links.
