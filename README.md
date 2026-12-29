# Video Finder 4.0

Atualização do Video Finder 3.0. Mantém FastAPI e yt-dlp, com interface responsiva, análise da publicação, prévia direta quando a plataforma fornece um endereço reproduzível, download com indicador de progresso e histórico local no navegador.

## Arquivos
- `main.py`: API FastAPI e integração com yt-dlp.
- `index.html`: interface e histórico local.
- `requirements.txt`: dependências.

## Publicar no Render
**Build Command**
```bash
pip install -r requirements.txt
```

**Start Command**
```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```

## Atualizar o projeto existente
1. Abra o repositório do Video Finder no GitHub.
2. Substitua `main.py`, `index.html`, `requirements.txt` e `README.md` pelos arquivos desta pasta.
3. Faça commit das alterações.
4. Aguarde o deploy automático no Render. Se necessário, use **Manual Deploy → Deploy latest commit**.

## O que mudou
- Interface renovada e adaptada a celular e computador.
- Prévia em player HTML5 quando o extrator fornece uma URL HTTPS reproduzível.
- Mensagem clara quando não há prévia direta disponível.
- Download em fluxo com indicador de progresso quando o navegador recebe o tamanho do arquivo.
- Histórico local com reprodução, novo download e exclusão.
- Feedback visual e som curto ao concluir o download.
- Diretório temporário exclusivo por download, evitando colisões entre pedidos simultâneos; remoção após a resposta.

## Limitações
- Apenas publicações públicas e acessíveis do X e Reddit.
- Não usa cookies, sessões de terceiros, login, nem contorna DRM ou restrições.
- A prévia depende de o extrator fornecer um endereço de mídia reproduzível; alguns navegadores/plataformas podem bloquear a reprodução direta.
- O histórico fica no armazenamento do navegador/dispositivo. Não sincroniza entre dispositivos e pode ser apagado pelo navegador ou ao limpar os dados do site.
- A compatibilidade depende das mudanças das plataformas e do yt-dlp. Não há garantia de funcionamento com todas as publicações.
- Limite máximo configurado: 150 MB por arquivo.

Use somente conteúdo que você tenha direito de baixar e respeite os termos das plataformas.
