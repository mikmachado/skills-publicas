# Balão realista: skill para o Claude Code

Um **balão de mensagem que parece de verdade**, reagindo aos seus **gestos reais**, em 5 cenas montadas com transições:

- **Luz**: a sala escurece; você puxa uma cordinha que desce do teto e uma caixa de luz de acrílico em forma de balão acende piscando e ilumina o quarto
- **Murro**: soco por baixo e o balão quebra em poucos **blocos 3D grossos** que giram com perspectiva. Um bate na sua cabeça e quica, os outros deitam no chão, e sobe um pozinho brilhante
- **Tesoura**: uma tesoura de verdade corta o balão "Eu não | sei fazer" de baixo para cima; a metade "Eu não" cai para o lado e sobra a frase positiva
- **Sopro**: você sopra por uma canetinha e um balão-card de vinil com "IDEIA" enche **preso na ponta da caneta**, sobe, fica atrás de você e você estoura em confete que fica no chão
- **Lente**: uma notificação de vidro fosco está na lente e você a apaga limpando a câmera com a manga

Tem também o balão **"Como faz isso?"** levando um murro, para usar como gancho. Entre as cenas entram whip pan e zoom com whoosh. Só efeitos sonoros, e vídeo **HDR do iPhone continua HDR**. Tudo é feito com código, sem After Effects.

![](guia/imagens/video.jpg)

**[Guia completo no Google Docs](https://docs.google.com/document/d/1xbUwOHLLs3Cs36oDw6Eyngj20SHVmvG2sdWNVjLXwpE/edit)**: como gravar, como pedir ao Claude e o que dá para trocar. · [Imagens de cada efeito](guia/README.md)

## Como instalar

1. Tenha o [Claude Code](https://claude.com/claude-code) num **Mac** com `ffmpeg`, Python 3 e o `swiftc`:
   ```bash
   brew install ffmpeg
   pip3 install numpy opencv-python pillow scipy
   xcode-select --install
   ```
2. Para o recorte da pessoa (uma vez, ~2 GB):
   ```bash
   python3 -m venv ~/.venv-baloes && ~/.venv-baloes/bin/pip install torch transformers pillow opencv-python
   ```
3. Baixe o repositório [skills-publicas](https://github.com/mikmachado/skills-publicas) e copie esta pasta para as skills do Claude:
   ```bash
   git clone https://github.com/mikmachado/skills-publicas.git
   mkdir -p ~/.claude/skills
   cp -R skills-publicas/edicao-de-video/balao-realista ~/.claude/skills/
   ```
   (ou **Code → Download ZIP**, descompacte e copie a pasta `edicao-de-video/balao-realista` para `~/.claude/skills/`)
4. Abra o Claude Code numa pasta de trabalho e peça, por exemplo:
   > "Edita com a skill balao-realista. Os clipes estão em ~/Desktop/baloes (luz, murro, tesoura, sopro, lente). Texto da luz: '5 efeitos que ninguém pula'. O venv do recorte está em ~/.venv-baloes."

## Dicas de gravação

- **Celular no tripé, parado**, vertical (9:16). Grave um clipe curto por efeito.
- Deixe **bastante espaço acima da cabeça** e um pouco de **chão visível dos lados das pernas**.
- Parede lisa ajuda. **Comece cada clipe parada ~1 s** antes do gesto.
- **Luz:** feche a mão ao lado da cabeça como se pegasse uma bolinha e puxe.
- **Murro:** o soco vai bem alto. Logo depois, se encolha ou ponha a mão na cabeça.
- **Tesoura:** suba a tesoura de baixo até acima da cabeça, abrindo e fechando.
- **Sopro:** use uma canetinha de cor viva (rosa funciona) e sopre umas 9 vezes. Depois tire a caneta, olhe para cima e estoure com a ponta.
- **Lente:** olhe para a câmera e limpe a lente com a manga.

Os efeitos sonoros em `sfx/` são sintetizados por `scripts/gerar_sfx.py` e livres para usar.

Feito com o Claude.
