# Efeitos contados (7 efeitos): skill para o Claude Code

Um Reels falado em que **a edição é o assunto**: você diz que a diferença entre o vídeo que a pessoa pula e o que ela assiste até o final são 7 efeitos, e cada efeito acontece na hora em que você fala dele, com um **contador "EFEITOS n/7"** no topo da tela.

1. **Congelar + etiquetas:** o vídeo começa cru, congela e ganha "sem título", "sem nada", "sem legenda".
2. **Antes / depois:** um divisor atravessa a tela e entram a cor, o cenário e um título gigante atrás de você.
3. **Zoom digital:** tela de câmera com REC e mira no rosto, zoom em 1.5x e 2.0x na palavra certa.
4. **Texto atrás:** uma faixa de texto corre por trás de você.
5. **Posts em órbita:** as capas dos seus posts giram em volta do corpo.
6. **Etiqueta que segue:** uma etiqueta fica presa no objeto que você mexe (uma caneca, por exemplo), e a câmera atravessa o objeto.
7. **Balão de comentário:** digita a palavra do seu CTA, e o vídeo volta ao cru para o loop.

No meio, o texto "o vídeo que você PULA" x "ASSISTE ATÉ O FINAL" aparece no peito e o contador mostra "você já viu 2" com miniaturas dos dois primeiros efeitos.

Cerca de 34 s, 9:16. Fala em 1.2x, cortes presos à fala e efeitos sonoros sintetizados (sem música: você escolhe ao postar). **HDR do iPhone continua HDR.** Tudo é feito com código.

![](guia/imagens/00.jpg)

**[Guia passo a passo no Google Docs](https://docs.google.com/document/d/1cGdlTbFWPZKTPsg_SRabsSBiS7lahVeP-xBSVvRe5G4/edit)**: o roteiro para gravar, prompts para colar no Claude e o que dá para trocar. · [Versão aqui no GitHub](guia/README.md)

## Como instalar

1. Tenha o [Claude Code](https://claude.com/claude-code) num **Mac** com `ffmpeg`, Python 3 e o `swift`:
   ```bash
   brew install ffmpeg
   pip3 install numpy opencv-python pillow faster-whisper
   xcode-select --install
   ```
2. Baixe o repositório [skills-publicas](https://github.com/mikmachado/skills-publicas) e copie esta pasta para as skills do Claude:
   ```bash
   git clone https://github.com/mikmachado/skills-publicas.git
   mkdir -p ~/.claude/skills
   cp -R skills-publicas/edicao-de-video/efeitos-contados ~/.claude/skills/
   ```
   (ou **Code → Download ZIP**, descompacte e copie a pasta `edicao-de-video/efeitos-contados` para `~/.claude/skills/`)
3. Abra o Claude Code numa pasta de trabalho e peça, por exemplo:
   > "Edita com a skill efeitos-contados os vídeos da pasta ~/Downloads/7-efeitos. O objeto é uma caneca verde, as capas dos meus posts estão em ~/Downloads/capas e a palavra do CTA é CANECA. Me mostra as prévias antes de renderizar."

## Dicas de gravação

- **Celular parado (tripé)**, vertical, você de frente, da cintura para cima, com espaço acima da cabeça.
- **Parede clara e lisa** atrás e **roupa escura** (o texto fica no peito).
- **Um objeto de cor viva** para o efeito 6, de cor diferente da roupa e do fundo. Mexa devagar e termine levando até a lente.
- Uma frase por vez, com meio segundo parado antes e depois. Pode gravar em vários takes.
- Comece com a mão de "pare" e termine apontando para cima, onde o balão aparece.

Feito com o Claude.
