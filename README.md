# Video Finder 7.4

## Interface 7.4
- Detecta celular ou desktop durante a tela inicial e aplica layout adaptado.
- Layout mobile vertical com controles maiores; layout desktop com duas colunas e painel de atividade.
- Menu lateral deslizante, transições entre início e histórico e animações discretas.
- Efeitos sonoros sintetizados no navegador, com controle para silenciar.
- Histórico local no navegador (até 40 itens), com abrir, baixar novamente e excluir com confirmação.
- Mantém o backend FastAPI e o mecanismo yt-dlp da versão anterior.

## Instalação e Render
Build command: `pip install -r requirements.txt`
Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`

Variáveis opcionais:
- `MAX_FILE_MB=500`
- `EXTRACT_TIMEOUT=35`
- `LOG_LEVEL=INFO`

## Observações
O histórico fica no armazenamento local do navegador e não sincroniza entre aparelhos. O layout é escolhido pela largura da tela e por sinais do navegador, e se adapta novamente quando a janela muda de tamanho ou o aparelho gira.
A prévia prepara o vídeo no servidor antes da reprodução; não é streaming instantâneo. O suporte depende dos extratores públicos do yt-dlp e das regras e disponibilidade de cada plataforma. Não há bypass de login, privacidade, DRM, paywall ou restrições de acesso. Use apenas conteúdo público que você tem autorização para baixar.
