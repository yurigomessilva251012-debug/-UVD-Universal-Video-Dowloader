# Video Finder — atualização Reddit

Atualização inicial para consultar publicações públicas do Reddit que forneçam um arquivo de vídeo direto.

- `POST /api/inspect`: identifica vídeo público de post do Reddit.
- `GET /api/reddit/download`: entrega o arquivo quando disponível.
- `GET /api/health`: teste de saúde.

Limitações: sem acesso a conteúdo privado, login, DRM ou restrições da plataforma. Reddit pode limitar consultas; arquivos acima de 150 MB não são servidos nesta versão.
