# Video Finder 3.0

Versão aprimorada do Video Finder para publicações públicas e acessíveis do X (Twitter) e Reddit.

## Arquivos
- `main.py`: API FastAPI e integração padrão com yt-dlp.
- `index.html`: interface responsiva para celular e computador.
- `requirements.txt`: dependências.
- `README.md`: este guia.

## Publicar no Render
**Build Command**
```bash
pip install -r requirements.txt
```

**Start Command**
```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```

Não precisa criar variável de ambiente manualmente. O Render fornece `PORT`.

## Atualizar seu projeto existente
1. Abra o repositório do Video Finder no GitHub.
2. Entre em cada arquivo (`main.py`, `index.html`, `requirements.txt` e `README.md`).
3. Substitua o conteúdo pelo arquivo correspondente desta versão.
4. Faça **Commit changes**.
5. No Render, aguarde o deploy automático. Se não iniciar, use **Manual Deploy → Deploy latest commit**.

## Melhorias desta versão
- Mais tentativas para falhas transitórias de rede e fragmentos.
- Mensagens de erro mais específicas para links inválidos, publicações removidas, limites temporários e falhas de conexão.
- Validação HTTPS e de domínios permitidos.
- Recusa links de playlists e limita arquivos a 150 MB.
- Limpeza do arquivo temporário depois que a resposta termina.

## Limitações importantes
- Somente links públicos e acessíveis do X e Reddit.
- Não usa cookies/sessões de terceiros e não contorna login, DRM, privacidade ou restrições da plataforma.
- O suporte depende das mudanças dos serviços e da versão atual do yt-dlp. Alguns vídeos não poderão ser obtidos; não existe garantia de funcionar com todos.
- Use apenas conteúdo que você tenha direito de baixar e respeite os termos da plataforma.
