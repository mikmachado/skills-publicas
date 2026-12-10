---
name: colagem-de-rosto
description: Edita um Reels/TikTok 9:16 SEM FALA, só com a pessoa fazendo expressões, como colagem de rosto de ~16 s - retângulos do rosto (olhos, boca, nariz, testa, bochechas) de momentos diferentes trocando o tempo todo sobre o rosto, em P&B esverdeado sobre papel cinza texturizado, busto em borda de papel rasgado; abertura com um olho e a boca soltos no papel e título em itálico, corte casado (olhos no mesmo lugar), câmera que salta pelo rosto a cada batida (testa, boca, lados) com borrão de movimento, flash de negativo, câmera abre para a cabeça com papel em volta, tarjas laranja com frases presas a cada expressão, fitinhas laranja piscando e final em que o "!" cai, gira e as letras da frase saem dele em arco e quicam na linha (papel claro x grafite esverdeado com letras laranja). Trilha 120 bpm e efeitos sonoros sintetizados presos aos eventos (papel, whoosh, fita, glitch, baques, cliques das letras); HDR mantido. Use quando pedirem "colagem de rosto", "rosto em retângulos", "rosto recortado em pedaços", "colagem de expressões", "vídeo sem fala só com expressões", "todas as suas versões", "a que…", "letras em arco no final", "colagem de rosto em retângulos estilo editorial", ou "edita igual ao vídeo da criatividade x algoritmo".
---

# Colagem de rosto

O vídeo bruto é a pessoa olhando para a câmera e fazendo expressões, sem falar. A skill escolhe trechos de 1 a 2,5 s de cada expressão e os alinha pelos olhos. Com eles, monta uma colagem: o rosto base de um trecho, com retângulos de outros trechos trocando por cima. Os textos contam uma história, uma frase por expressão.

Requisitos:
- macOS, porque usa o Vision da Apple via `swiftc` para achar o rosto e recortar a pessoa;
- `ffmpeg` com libx265;
- Python 3 com `numpy opencv-python pillow scipy`;
- as fontes do sistema Futura e Baskerville.

Rode os scripts com `python3 -I`. Neste documento, `<skill>` é a pasta desta skill e `PASTA` é a pasta do projeto.

## Linha do tempo (fixa, 30 fps, 475 quadros = 15,8 s)

| quadros | o que acontece | papel no `projeto.json` |
|---|---|---|
| 0–44 | papel liso: primeiro um olho, depois o par de olhos e a boca soltos; o título entra em itálico | `abertura_olhos`, `abertura_boca`, `titulo` |
| 45 | **corte casado**: close no rosto com os olhos no mesmo lugar da tela; baque grave e a batida começa | — |
| 45–104 | close; a câmera salta (testa ↔ boca ↔ lados) a cada batida; tarja 1 | `close1`, `tarjas[0]` |
| 105–164 | idem; tarja 2 | `close2`, `tarjas[1]` |
| 165–167 | flash de negativo com glitch | `negativo` |
| 168–209 | a câmera abre devagar até a cabeça com papel em volta; só uma subida na música | `abrindo` |
| 210–329 | aberto, com deriva leve; texto no topo; tarjas 3 a 6 (1 s cada, sobrepondo um pouco) | `aberto` (lista, troca a cada 30 quadros), `topo`, `tarjas[2..5]` |
| 330–374 | os retângulos somem um a um; a música abafa | `saida` |
| 375–474 | cartão final: o "!" cai, gira e vai para o fim da frase; as letras saem em arco e quicam; o fundo alterna papel e grafite esverdeado com letras laranja; a música para seca (tape stop), restam baques, cliques e whoosh | `final` |

**Expressões que combinam com cada papel:**
- `close1`: olhar de lado ou desconfiado.
- `close2`: risada.
- `negativo`: piscadinha, ou qualquer expressão rápida.
- `abrindo`: sobrancelha levantada.
- `aberto`: pensando, "oh!" de surpresa, segurando o riso, queixo pra cima. A última expressão da lista é a "virada" da história.
- `saida`: sorriso.
- `abertura_olhos`: olhos olhando para cima ou de lado.
- `abertura_boca`: biquinho.

O mesmo trecho pode aparecer em vários papéis. Todos os trechos (não só os dos papéis) viram retângulos trocando por cima do rosto, então 8 a 12 trechos é o ideal.

## O que aprendemos fazendo o vídeo original (não repetir os erros)

- **Nunca encher a tela inteira.** O papel tem que aparecer sempre em volta da cabeça e abaixo do busto rasgado. Uma versão em que o rosto se montava em blocos até cobrir a tela foi reprovada ("muito ruim").
- **A transição da abertura para o close é um CORTE CASADO**: os olhos ficam exatamente no mesmo ponto da tela antes e depois. Uma transição animada ficou "estranha".
- **A câmera tem que passear**: ora no topo (testa e olhos), ora embaixo (boca e queixo), ora para os lados. São saltos rápidos de 7 quadros, com freio no fim, caindo na batida, e deriva lenta entre eles. Uma descida reta e contínua ficou sem graça. A lista `KEYS` em `montar.py` define os enquadramentos.
- **O som faz toda a diferença no conceito.** No final, a música para seca e sobram só baques graves com o "tum" subindo, cliques das letras e um whoosh, como na referência.
- **Nada de vermelho.** Os elementos novos ficam na paleta da colagem: papel cinza, pele P&B esverdeada e grafite esverdeado. O laranja é o único acento, complementar ao verde; amarelo some no papel cinza. Um final vermelho foi vetado por não casar com o design.
- **Os textos falam com quem assiste** ("sua", "você"). O espectador tem que se ver no vídeo.
- **O "!" do final fica no FIM da frase.** Ele não vira "i", então a frase pode começar com qualquer letra. Se a frase não terminar em "!", o script coloca.
- Tarjas longas (até ~45 caracteres cabem) são empurradas automaticamente para dentro da tela.
- **HDR do iPhone continua HDR** (HLG 10 bits): tudo é composto direto no sinal HLG. Vídeo SDR também funciona: a saída sai em bt709.

## Gravação (passe para a pessoa)

- Celular parado (tripé), vertical, rosto de frente para a câmera, com espaço acima da cabeça e os ombros aparecendo.
- Fundo liso e luz frontal suave.
- **Sem falar.** Faça uma expressão por vez e segure cada uma ~2 s: pensando, biquinho, sorriso, piscadinha, sobrancelha levantada, risada, olhar desconfiado de lado, segurando o riso, "oh!", queixo pra cima. Uns 40 s a 1 min de bruto bastam.
- Mexa pouco a cabeça. Os olhos são a âncora do alinhamento.

## Passo a passo

1. **Analisar** (acha o rosto em todos os quadros e faz as folhas de contato):
   ```bash
   bash <skill>/scripts/analisar.sh /caminho/video.MOV PASTA
   ```
   Olhe `PASTA/analise/folha_*.jpg`: um quadro por segundo, com o tempo escrito, e "sem rosto" onde o Vision falhou.
   - **Use uma janela contínua de 15 a 25 s** com a maior variedade de expressões, quando a pessoa pedir só uma parte ou o bruto for longo. Corte fora:
     - o começo e o fim (ajeitando a câmera);
     - os giros de cabeça (de costas ou de perfil);
     - as mudanças de distância.

     Num bruto de 1min25s, por exemplo, a melhor janela foi a de 24 a 47 s.
   - Para achar os ápices, faça a folha de zoom (5 quadros por segundo, só o rosto, tempo com 1 decimal):
     ```bash
     python3 -I <skill>/scripts/folhas.py PASTA 24 36
     ```

2. **Escrever `PASTA/projeto.json`**, a partir de `<skill>/exemplos/criatividade-algoritmo.json`:
   - `video`: caminho do bruto.
   - `trechos`: `nome: [início em s, duração em s]`, de 0,6 a 2,5 s cada (ápices curtos, como piscadinha ou bochecha cheia, podem ter 0,6 s: o trecho vai e volta), só onde a expressão está no ápice. Evite trechos com a mão no rosto.
   - `papeis`: veja a tabela acima.
   - `titulo`: 1 a 3 linhas curtas (até ~25 caracteres cada). É o gancho, uma pergunta para quem assiste.
   - `tarjas`: 6 frases na ordem das expressões: `close1`, `close2`, depois as 4 do `aberto`. Use `""` para pular uma.
   - `topo`: texto pequeno no topo durante a parte aberta (pode ser `""`).
   - `final`: a frase curta do cartão final, até ~16 caracteres.

   Proponha 2 ou 3 opções de texto para a pessoa escolher antes de renderizar. Elas devem formar um arco: problema → tensão (no negativo) → virada na última expressão → final.

3. **Prévia** (recorta os trechos, segmenta a pessoa e gera uma grade de quadros, sem render):
   ```bash
   bash <skill>/scripts/rodar.sh PASTA previa
   ```
   Confira `PASTA/analise/previa.jpg`:
   - os olhos alinhados no corte (quadros 44 e 45);
   - o papel aparecendo em volta;
   - as tarjas dentro da tela;
   - o final legível.

   Outros quadros:
   ```bash
   python3 -I <skill>/scripts/montar.py PASTA quadros 50,60,70 analise/x.jpg
   ```

4. **Render final** (cerca de 3 min). Gera `saida/colagem.mp4` (cheio) e `saida/colagem-leve.mp4` (crf 26, para mandar pro celular):
   ```bash
   bash <skill>/scripts/finalizar.sh PASTA
   ```

## Ajustes comuns

- **Enquadramentos e saltos da câmera:** `KEYS` em `montar.py`. Cada item é `(quadro de chegada, duração do movimento, zoom, x, y do ponto no centro da tela)`, no espaço alinhado de 1080x1920, com os olhos em y=440, a boca em ~600 e a testa em ~330. Zoom acima de 2,5 começa a encher a tela.
- **Densidade de trocas dos retângulos:** `agenda()` (`p_on` e duração rápida/lenta).
- **Cores:** `LAR_Y/LAR_CB/LAR_CR` (laranja, sinal HLG); tinta da pele em `colagem()` (`Cb`, `Cr`).
- **Som:** em `som.py`, `mel`/`mel2` (melodia), `bas` (baixo), os níveis de cada `add(...)` e a mistura `mus * 0.55 + sfx * 0.9`. A batida é 120 bpm = 15 quadros. Se mudar `KEYS`, mantenha as chegadas em múltiplos de 15 a partir do quadro 45.
- **Escala e inclinação do rosto:** `recortar.py` alinha cada quadro pelo meio dos olhos, deixa a linha dos olhos na horizontal (corrige cabeça inclinada) e normaliza o tamanho pela distância entre os olhos (`IO`). Se o rosto ficar grande ou pequeno demais, mude `IO`.
