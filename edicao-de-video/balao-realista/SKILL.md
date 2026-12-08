---
name: balao-realista
description: Edita um Reels/TikTok 9:16 com 5 efeitos de balão REALISTAS presos aos gestos da pessoa, montados com transições - LUZ (a sala escurece, ela puxa uma cordinha que desce do teto e uma caixa de luz de acrílico em forma de balão de mensagem acende piscando e ilumina o quarto), MURRO (soco por baixo e o balão de acrílico quebra em poucos blocos 3D grossos girando com perspectiva, um bloco bate na cabeça dela e quica, os outros deitam no chão, pozinho brilhante), TESOURA (a tesoura real corta o balão "Eu não | sei fazer" de baixo para cima e a metade "Eu não" cai para o lado, sobrando a frase positiva), SOPRO (ela sopra por uma canetinha e um balão-card de vinil com "IDEIA" enche preso na ponta da caneta, sobe, assenta atrás dela e ela estoura em confete que fica no chão) e LENTE (notificação de vidro fosco na lente que ela apaga com a manga). Só efeitos sonoros, HDR mantido, whip pan e zoom com whoosh entre as cenas; também faz o balão "Como faz isso?" levando um murro para gancho. Use quando pedirem "balão realista", "efeitos de balão", "balão que acende/quebra em blocos/é cortado/enche/estoura", "balão 3D", "puxar a cordinha e acender", "murro no balão", "soprar balão pela caneta", "notificação na lente", "limpar a câmera com a manga", "comente CÓDIGO".
---

# Balão realista: 5 efeitos

Cada cena é um clipe curto com a câmera PARADA. O balão é desenhado no lugar certo do quadro e reage ao gesto real da pessoa: punho rastreado, quadro do soco, ponta da tesoura, ponta da canetinha, braço que esfrega a lente. Depois as 5 cenas são montadas com transições.

| cena | o que a pessoa faz | o que aparece |
|---|---|---|
| **luz** | levanta o braço e puxa uma cordinha imaginária ao lado da cabeça | a sala fica escura; a caixa de luz de acrílico em forma de balão ("4 efeitos que / ninguém pula") acende piscando como fluorescente e ilumina o quarto; a conta da cordinha some dentro do punho |
| **murro** | soca para cima e, logo depois, se encolhe / põe a mão na cabeça | o balão de acrílico (3 comentários ruins, ou uma pergunta grande) quebra em ~8 **blocos 3D grossos**; um bate no alto da cabeça e quica; os outros deitam no chão; pozinho brilhante, fios soltos balançando, tremida |
| **tesoura** | sobe uma tesoura (de verdade) de baixo até acima da cabeça, cortando | o corte sobe junto com a ponta; o balão "Eu não \| sei fazer" parte e a metade "Eu não" cai para a esquerda e sai da tela; "sei fazer" fica quicando nos fios |
| **sopro** | sopra por uma canetinha/canudo colorido (~9 sopros), tira a caneta, olha para cima e estoura com a caneta | o balão-card de vinil "IDEIA" enche **com a boca na ponta da caneta**, sobe e assenta atrás dela; estouro com flash, pedaços e 320 confetes que ficam no chão |
| **lente** | olha para a câmera e limpa a lente com a manga | uma notificação de vidro fosco ("Seu Reels teve 12 visualizações") está na lente desde o 1º quadro e some em faixas onde a manga passa |

Requisitos: macOS (Vision da Apple via `swiftc`; fonte Avenir Next do sistema), `ffmpeg` e Python 3 com `numpy opencv-python pillow scipy`. O recorte da pessoa usa um venv com `torch transformers` (SegFormer); reaproveite `~/dev/linhas-animadas/.venv` se existir. Rode os scripts com `python3 -I`; aqui, `<skill>` é a pasta desta skill. Os valores de exemplo, que são os do vídeo aprovado, estão em `exemplos/*.json`.

## O que aprendemos fazendo o vídeo original (não repetir os erros)

- **O balão tem que estar FISICAMENTE ligado ao gesto.** No sopro, um balão que enche "perto" da boca foi chamado de *falha gravíssima*. Também não funcionaram:
  - letras soltas enchendo;
  - um canudo transparente contornando o rosto;
  - um gargalo/cabinho ligando a caneta ao balão ("bem ruim, não realista").

  O que funcionou: **a boca do balão encaixada direto na ponta da canetinha**, rastreada quadro a quadro. A criadora não se importou de o balão cobrir o rosto enquanto enche: "o mais importante é a conexão".
- **Nada fino e rápido passa ATRÁS da pessoa.** A metade da tesoura caindo por trás dela ficou "transparente", um fantasma no ombro. Isso aconteceu com a SegFormer e também com a máscara do Vision somada a ela. A solução aprovada é cair **para o lado e sair da tela**. O balão grande e lento do sopro pode assentar atrás da cabeça: a borda é estável e dá certo.
- **Murro = poucos BLOCOS grossos, não cacos finos.** Cacos de vidro finos ficaram chapados, e mesmo com espessura não convenceram. A referência que a criadora amou tem ~8 blocos extrudados (espessura 38 px) girando em 3D com perspectiva, a face com o texto do balão, o verso liso, as laterais sombreadas e um pozinho brilhante. Os blocos caem devagar (G=1700) e deitam no chão.
- **Um bloco bate na cabeça** no instante em que ela se encolhe, e quica para o lado. Mire **acima** do ponto da cabeça (`acima_cabeca` 95 px): mirando no rosto, o bloco cobre o rosto e isso foi apontado como erro.
- **A frase da tesoura vira positiva:** "Eu não | sei fazer". O corte fica entre as palavras e os fios seguram só a metade direita.
- **Na lente, a notificação já está na tela no 1º quadro**, com o "ding" logo no começo. Não precisa de entrada animada.
- **Luz:** o estilo `branco` (caixa de luz de acrílico leitoso com letra grafite) foi o aprovado. Existem também `neon`, `vidro` e `laranja`. A cordinha vem **do teto, ao lado do balão**, e não pendurada nele.
- **Transições entre os efeitos** deixam o vídeo mais interessante: whip pan para a esquerda, zoom com flash, whip para cima e whip para a direita, com 8 quadros de sobreposição e um whoosh em cada uma.
- **Só efeitos sonoros** (sem o som original). **HDR do iPhone continua HDR** (HLG 10 bits): tudo é desenhado no sinal HLG. Nunca converta para SDR.
- Antes do render completo, sempre confira stills (`--stills`) nos quadros-chave.

## Gravação (passe para a pessoa)

- **Celular no tripé, sem mexer**, 9:16, 30 fps. Um clipe por efeito, de 5 a 15 s cada.
- Deixe **espaço acima da cabeça** (o balão fica lá) e um pouco de **chão visível dos lados das pernas** (é onde os blocos e o confete pousam).
- Parede lisa ajuda: a tesoura e a mão são achadas por diferença com a parede limpa.
- **Comece cada clipe parada ~1 s antes do gesto.** Esses quadros sem mão viram a "parede limpa".
- Sopro: use uma canetinha/canudo de **cor viva** (rosa funciona) e sopre umas 9 vezes; o trecho fica 3x mais rápido.
- Lente: comece olhando para a câmera e limpe com a manga passando pelo meio da tela.

## Passo a passo

Uma pasta por cena, cada uma com o seu `cena.json`:
```bash
mkdir -p ~/dev/meus-baloes/{luz,murro,tesoura,sopro,lente} && cd ~/dev/meus-baloes/luz
bash <skill>/scripts/preparar.sh /caminho/clipe-luz.MOV       # base.mp4 (HDR), quadros/NNNN.jpg, f/todos.jpg
cp <skill>/exemplos/luz.json cena.json
```
Olhe `f/todos.jpg` (um quadro a cada 5, numerados) e meça com a grade, que já traz as coordenadas escritas em px de 1080x1920:
```bash
python3 -I <skill>/scripts/grade.py 60 140 4
```
**Atenção à numeração:** `quadros/NNNN.jpg` e `grade.py` contam do 1. Os campos de quadro do `cena.json` contam do 0 (quadro do vídeo = número da imagem − 1). Exceções, que usam a numeração das imagens: `parede_limpa`, `caneta_faixa` e os argumentos de `mascara.py` e `caneta.py`.

### luz
- `bash <skill>/scripts/maos.sh 60 140 maos.json` rastreia as mãos no trecho do puxão (números das imagens). Em `maos_q0`, coloque o 1º quadro desse trecho.
- `pega`: quando a mão fecha na conta. `solta`: quando ela solta. `acende`: o fim do puxão, normalmente igual a `solta`.
- `corda.teto`: x do teto acima da mão, ao lado do balão. `corda.comprimento`: até a altura onde a mão fecha.
- `balao`: centro x, topo e base acima da cabeça. O `rabo` aponta para a cabeça.
- `linhas`: as 2 linhas do texto. `q0`/`q1`: o trecho que vai para o vídeo.

### murro
- `impacto` e `ponto`: o quadro e o ponto onde o punho toca a base do balão.
- `cabeca_q` e `cabeca`: o quadro em que ela se encolhe e o ponto no alto da cabeça. Use `null` para nenhum bloco bater.
- `caixa` [x0, x1, y0, y1] e `rabo`: posição do balão, com a base na altura que o punho alcança.
- `chao`: faixa y do chão visível. `pernas`: faixa x onde os blocos não pousam.
- `comentarios` (3), ou `pergunta` para o balão de gancho (`exemplos/murro-pergunta.json`, "Como faz isso?").
- Recorte do braço na frente do balão, só nos quadros do soco:
  `~/dev/linhas-animadas/.venv/bin/python <skill>/scripts/mascara.py 68-80`

### tesoura
- `entra`: a ponta chega na base. `rasga`: a ponta passa do topo. `fim_rasgo`: o balão parte (3 a 4 quadros depois).
- `tiques`: cada fechada da tesoura (som).
- `corte_x`: o x por onde a tesoura sobe; o texto se divide ali.
- `parede_limpa`: quadros sem mão na frente do balão.
- `mascara.py` nos quadros depois de `fim_rasgo` faz o braço ficar na frente da metade que cai.

### sopro
- Rastreie a canetinha por cor:
  `python3 -I <skill>/scripts/caneta.py 19 239 400 650 800 1100 --cor rosa`
  Os argumentos são: quadros, depois a região x0 y0 x1 y1 perto da boca. Confira em `f/caneta.jpg`.
- `trechos`: [início, fim, passo]. Passo 3 acelera o sopro e o olhar; passo 1 fica em tempo real perto do estouro.
- `inicio`: começa a encher. `solta`: ela tira a caneta. `estouro`: a caneta toca o balão. Os três precisam ser quadros que existem nos `trechos`.
- `caneta_faixa`: os quadros do caneta.json usados, até `solta`. `caneta_offset`: [0, 16] encaixa a boca do balão na ponta.
- `alto` e `alvo`: por onde o bico sobe e onde assenta, atrás da cabeça. Ajuste para o `estouro` cair onde a caneta toca.
- Máscaras da pessoa em todos os quadros depois de `solta` (o balão e a fitinha ficam atrás dela). É lento, rode em segundo plano:
  `mascara.py "222-222,225-225,..."` (de 3 em 3, como os trechos).
- O sprite do balão sozinho pode ser visto com `python3 -I <skill>/scripts/chatbal.py`, que gera `f/chatbal.jpg`.

### lente
- `caixa`: a notificação em cima do rosto. `limpa`: quando a manga começa. `sumir`: quando o restinho some.
- `titulo` e `sub`: os textos. O ícone é genérico, sem logo de marca.

### Conferir, renderizar e montar
```bash
python3 -I <skill>/scripts/<cena>.py --stills 80 112 150      # f/s_QQQQ.png  (no sopro: índices do quadro de SAÍDA)
bash <skill>/scripts/cena.sh <cena>                            # <cena>.mov (HDR) + <cena>-celular.mp4, com SFX
```
Na pasta-mãe, copie `exemplos/montagem.json` (ordem das cenas e transições `esq|dir|cima|baixo|zoom|corte`) e rode:
```bash
python3 -I <skill>/scripts/montar.py balao-realista            # balao-realista.mov + balao-realista-celular.mp4
```
`--stills` grava os quadros do meio das transições em `f/` para conferir.

Tempo: cada cena leva de 1 a 4 minutos para renderizar e a montagem ~4 minutos. A SegFormer leva ~5 s por quadro.

## Arquivos
- `scripts/comum.py`: HLG, leitura e gravação em 16 bits, colagem, `cena.json`.
- Um motor por cena: `luz.py` (com `placa.py`: os 4 estilos da caixa de luz), `murro.py` (com `blocos3d.py`), `tesoura.py`, `sopro.py` (com `chatbal.py`: o balão-card de vinil), `lente.py`.
- Som e saída: `audio.py <cena>` (SFX sintetizados, −16 LUFS), `cena.sh` e `montar.py`.
- Apoio: `preparar.sh`, `grade.py`, `maos.sh` + `maos.swift` + `punho.py` (Vision), `mascara.py` (SegFormer), `caneta.py` e `gerar_sfx.py` (recria `sfx/`).
