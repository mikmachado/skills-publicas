# Colagem de rosto: skill para o Claude Code

Um Reels **sem fala**: você só faz expressões para a câmera e o Claude monta uma **colagem do seu rosto em retângulos**. Olhos, boca, nariz e testa de momentos diferentes trocam o tempo todo, em P&B esverdeado sobre papel cinza, com o busto em borda de papel rasgado.

- **Abertura:** um olho e a boca soltos no papel, com o título-pergunta em itálico.
- **Corte casado:** os olhos ficam no mesmo lugar e a câmera entra no rosto.
- **A câmera passeia:** salta para a testa, para a boca e para os lados a cada batida, com borrão de movimento.
- **Flash de negativo** e a câmera abre até a cabeça com papel em volta.
- **Tarjas laranja** com uma frase para cada expressão, e fitinhas laranja piscando.
- **Final:** o "!" cai, gira, e as letras da frase saem dele em arco e quicam na linha.
- **Trilha e efeitos sonoros** sintetizados e presos a cada evento: papel, whoosh, fita, glitch, baques e o clique de cada letra.

Cerca de 16 s, 9:16. **HDR do iPhone continua HDR.** Tudo é feito com código.

![](guia/imagens/04.jpg)

**[Guia completo no Google Docs](https://docs.google.com/document/d/1qMWedqiMrlI-WuHhaFQS98s4ROCXg4fLfDBXdyHpwPU/edit)**: como gravar, prompts para colar no Claude e o que dá para trocar. · [Imagens de cada cena](guia/README.md)

## Como instalar

1. Tenha o [Claude Code](https://claude.com/claude-code) num **Mac** com `ffmpeg`, Python 3 e o `swiftc`:
   ```bash
   brew install ffmpeg
   pip3 install numpy opencv-python pillow scipy
   xcode-select --install
   ```
2. Baixe o repositório [skills-publicas](https://github.com/mikmachado/skills-publicas) e copie esta pasta para as skills do Claude:
   ```bash
   git clone https://github.com/mikmachado/skills-publicas.git
   mkdir -p ~/.claude/skills
   cp -R skills-publicas/edicao-de-video/colagem-de-rosto ~/.claude/skills/
   ```
   (ou **Code → Download ZIP**, descompacte e copie a pasta `edicao-de-video/colagem-de-rosto` para `~/.claude/skills/`)
3. Abra o Claude Code numa pasta de trabalho e peça, por exemplo:
   > "Edita com a skill colagem-de-rosto o vídeo ~/Downloads/expressoes.MOV. O tema é criatividade x algoritmo. Me sugere os textos antes de renderizar."

## Dicas de gravação

- **Celular parado (tripé)**, vertical, de frente para a câmera, com os ombros aparecendo e espaço acima da cabeça.
- **Não fale.** Faça uma expressão por vez e segure cada uma ~2 s: pensando, biquinho, sorriso, piscadinha, sobrancelha levantada, risada, olhar desconfiado de lado, segurando o riso, "oh!" de surpresa, queixo pra cima.
- 40 s a 1 min de bruto bastam. Mexa pouco a cabeça.
- Luz suave de frente. O fundo não importa, porque a pessoa é recortada.

Feito com o Claude.
