# Video Finder 2.0

Atualização do projeto para X (Twitter) e Reddit, com interface responsiva.

## Arquivos
- `main.py`: API FastAPI e rotas de consulta/download via yt-dlp.
- `index.html`: interface renovada.
- `requirements.txt`: dependências.
- `README.md`: instruções.

## Render
Build Command:
`pip install -r requirements.txt`

Start Command:
`uvicorn main:app --host 0.0.0.0 --port $PORT`

Não é necessário alterar variáveis de ambiente.

## Limitações
- Apenas publicações públicas e acessíveis do X e Reddit.
- Não contorna login, DRM, conteúdo privado ou restrições de plataforma.
- A disponibilidade depende das mudanças dos serviços e do suporte atual do yt-dlp.
- Limite configurado: 150 MB por arquivo.
