# Video Finder 7.3

## Funcionalidades
- Extração por yt-dlp para X, Reddit, YouTube (incluindo Shorts quando o extrator reconhecer), Instagram (Reels e Stories públicos quando suportados), Rumble e outras plataformas listadas.
- Inspeção sem obrigar MP4, formatos adaptativos e tentativas alternativas.
- Diagnóstico separado para 403, 429, login, DRM, FFmpeg e falhas de rede.
- Histórico local no navegador: lista, reproduz prévia, baixa novamente e exclui com confirmação.
- Prévia servida pelo backend.

## Render
Build: `pip install -r requirements.txt`
Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`

Mantenha `main.py`, `index.html`, `requirements.txt` e `apt.txt` na raiz do repositório.

## Limites importantes
Stories só são processáveis quando o link é público e o extrator tem acesso normal ao conteúdo. Não há acesso a stories privados, conteúdo que exige login, DRM ou restrições de plataforma. O 403 do Reddit/Rumble pode ser uma recusa do próprio serviço ao IP do Render; não existe correção de código que garanta removê-la. Não usamos proxies rotativos nem mecanismos para contornar autenticação ou controles de acesso.

## Testes
`pytest -q` executa testes offline com extrator simulado. Eles verificam regras e fallbacks, não certificam que todos os links reais funcionem.
