---
name: efeitos-contados
description: Edita um Reels/TikTok 9:16 falado em que a pessoa promete "7 efeitos" e cada efeito aparece contado na tela (contador "EFEITOS n/7" com o nome do efeito), um por frase, preso às palavras da fala - começa cru, congela com etiquetas "sem título / sem nada / sem legenda", divisor antes/depois com título gigante atrás da pessoa, texto cinético no peito ("o vídeo que você PULA" x "ASSISTE ATÉ O FINAL" com barrinha), miniaturas reais dos 2 primeiros efeitos ("você já viu 2"), zoom digital com tela de câmera (REC, mira, 1.5x/2.0x), faixa de texto correndo atrás da pessoa, capas dos posts em órbita em volta do corpo, etiqueta que segue um objeto colorido na mão, travessia de câmera por dentro do objeto e balão de comentário digitando a palavra do CTA, com loop voltando ao vídeo cru. Opcional - troca a parede por um cenário gerado (ex. no Gemini) mantendo objetos na mão. Fala em 1.2x, cortes presos à fala, efeitos sonoros sintetizados, HDR do iPhone mantido. Use quando pedirem "7 efeitos", "efeitos contados", "vídeo contando os efeitos", "contador de efeitos na tela", "você já viu 2", "antes e depois da edição", "etiqueta seguindo a caneca/objeto", "balão de comentário com a palavra", ou "edita igual ao vídeo dos 7 efeitos".
---

# Efeitos contados (7 efeitos)

Um vídeo falado de ~34 s em que a edição é o próprio assunto: a pessoa diz que a diferença entre o vídeo que você pula e o que você assiste são 7 efeitos, e cada efeito acontece na hora em que é citado, com um contador no topo. O roteiro é fixo em 9 trechos; os textos, a palavra do CTA, o objeto, as capas e o cenário são do projeto.

Requisitos:
- macOS, porque o recorte da pessoa usa o Vision da Apple (`swift`);
- `ffmpeg` com libx265 e zscale;
- Python 3 com `numpy opencv-python pillow faster-whisper`;
- fontes do sistema Avenir Next e Impact.

Rode os scripts com `python3 -I`. Aqui `S` é `<skill>/scripts` e `PASTA` é a pasta do projeto.

## O roteiro (9 trechos, um por frase)

| trecho | a pessoa fala | o que a edição faz | marcas (palavra que dispara) |
|---|---|---|---|
| 0 | "Pare. Olhe bem esse vídeo." (mão de "pare") | vídeo cru; no fim congela 1,75 s: fundo perde cor, contorno branco e 3 etiquetas | — |
| 1 | "Você ia passar direto, né?" | divisor ANTES/DEPOIS atravessa a tela; do lado "depois" entram a cor, o cenário e o título gigante atrás dela | `divisor_de`, `divisor_ate` |
| 2 | "A diferença entre o vídeo que você pula e o que você assiste até o final são sete efeitos." | o título sobe; texto no peito: "PULA" some para cima, "ASSISTE ATÉ O FINAL" com barrinha enchendo, "7 EFEITOS"; nasce o contador 0/7 | `titulo_sai`, `l1`, `pula`, `troca`, `l2`, `assiste`, `ate`, `sao`, `sete`, `efeitos` |
| 3 | "E você já viu dois." | contador pula para 1 e 2; miniaturas reais do congelado e do antes/depois | `um`, `dois`, `frase` |
| 4 | "Três. O zoom na palavra certa." | 3/7 ZOOM DIGITAL: tela de câmera, zoom 1.5x e 2.0x no rosto, palavra gigante | `conta`, `zoom1`, `zoom2` |
| 5 | "Quatro. O texto passando atrás de você." | 4/7: faixa de texto corre atrás da pessoa | `conta`, `faixa` |
| 6 | "Cinco. Seus posts girando em sua volta." | 5/7: capas dos posts em órbita (passam atrás e na frente) | `conta`, `orbita` |
| 7 | "Seis. Uma etiqueta que segue a sua mão." (mexe um objeto colorido e leva até a câmera) | 6/7: cantos de rastreio e etiqueta presos ao objeto; a parte sem fala toca a 1,6x e a câmera atravessa o objeto | `conta`, `etiqueta` |
| 8 | "E sete é o que faz você comentar." (aponta para cima) | 7/7: balão digita a palavra do CTA; divisor volta ao vídeo cru para o loop | `conta`, `balao` |

A fala pode mudar, desde que cada trecho tenha os mesmos momentos. Cada marca é `"@palavra"` (ou `"@palavra#2"` para a segunda vez no trecho) ou um número de segundos dentro do trecho já acelerado.

## Gravação (passe para a pessoa)

- Celular parado em tripé, vertical, pessoa de frente, da cintura para cima, com espaço acima da cabeça (o contador e o balão ficam lá).
- **Parede clara e lisa** atrás. É ela que permite trocar o cenário sem falhas.
- **Roupa escura ou de cor diferente da parede e do objeto.** O texto do trecho 2 fica no peito, e branco sobre roupa clara não lê.
- **Um objeto de cor viva** na mão no trecho 6 (caneca, garrafa, livro), de cor que não exista na roupa nem no fundo. Mexer devagar de um lado para o outro e terminar levando até a lente.
- Uma frase por vez, com meio segundo parado antes e depois. Pode gravar em vários takes.
- No trecho 0, terminar parada com a mão de "pare" (é o quadro que congela). No 8, apontar para cima no fim.

## Passo a passo

### 1. Projeto

Copie `exemplos/projeto.json` para `PASTA/projeto.json` e preencha:

- `takes`: pasta dos vídeos brutos. `trechos`: 9 itens `{"arquivo", "de", "ate"}` em segundos do bruto. Para achar os tempos, transcreva cada take (`python3 -I $S/transcrever.py take.MOV -o x.json`) e corte ~0,1 s antes da primeira palavra e ~0,3 s depois da última.
- `posts`: pasta com 3 a 10 imagens (capas dos posts da pessoa). Menos de 8 são repetidas.
- `objeto`: `{"nome": "SUA CANECA", "cor": "verde"}`. Cores: verde, azul, vermelho, laranja, amarelo, rosa, roxo, ou `"hsv": [[h,s,v],[h,s,v]]` na escala do OpenCV.
- `cta`: `{"chamada": "COMENTA", "palavra": "CANECA", "linha": "e pegue o guia dessa edição"}`. Antes de fechar a palavra, pergunte se ela já foi usada em outro vídeo da pessoa (a resposta automática usa a palavra).
- `titulo`, `etiquetas`, `palavra_zoom`, `texto_atras`, `textos`, `nomes`, `acento` (cor RGB; combine com a roupa): opcionais, os padrões são os do vídeo original.
- `cenario`: `""` mantém a parede real; `"luz"` só relumina; um caminho de imagem 9:16 troca a parede (ver abaixo).

### 2. Preparar

```bash
python3 -I $S/sete.py PASTA prep        # ~5 min: corta em 1.2x, recorta a pessoa, transcreve
python3 -I $S/sete.py PASTA palavras    # palavras de cada trecho com o tempo
```

Compare as palavras com as marcas da tabela. O Whisper escreve números de jeitos diferentes ("3", "três", "seis", "7"), então quase sempre é preciso ajustar `marcas` dos trechos 4 a 8, por exemplo `"marcas": {"4": {"conta": "@3"}}`. Se uma marca não existir, o script diz qual e lista as palavras do trecho.

### 3. Conferir quadros antes de renderizar

```bash
python3 -I $S/sete.py PASTA ver f:1.2 1:1.3 2:1.9 2:3.9 2:5.6 3:1.7 4:2.2 5:1.8 6:2.6 7:2.4 7:3.7 8:0.1 8:3.2
```

As prévias saem em `PASTA/ver/` (`trecho:segundo`; `f` é o congelado). Elas ficam mais lavadas que o vídeo quando o bruto é HDR. Olhe:
- etiquetas do congelado sem cobrir o rosto;
- título atrás da cabeça e texto do peito sobre a roupa;
- mira do zoom no rosto;
- objeto inteiro, com os cantos em volta dele, e a etiqueta fora do rosto;
- balão acima da cabeça com a palavra inteira.

Se a posição estiver errada num trecho, corrija com `"geo": {"yt": topo da cabeça em px, "cx": centro, "e": escala}` dentro do trecho (o padrão sai do recorte).

### 4. Renderizar e revisar

```bash
bash $S/finalizar.sh PASTA      # ~8 min -> saida/7-efeitos.mp4 e 7-efeitos-celular.mp4
bash $S/folha.sh PASTA          # folhas de quadros em PASTA/ver para revisar
```

Olhe a folha geral e a do objeto quadro a quadro antes de entregar. Não há música: são só voz e efeitos sonoros, e a pessoa escolhe a trilha ao postar.

## Cenário novo (opcional)

A parede real pode ser trocada por uma imagem. Funciona melhor assim:

1. Tire um quadro do vídeo e peça a um gerador de imagem (ex.: Gemini) o **mesmo enquadramento com outro cenário**, e depois a versão **sem a pessoa**. Pontos de luz atrás (arandelas, spots) ficam bonitos.
2. Se só existir a versão com a pessoa: `python3 -I $S/placa.py imagem.jpg PASTA/cenario.png` apaga a pessoa preenchendo com a própria parede. Confira o resultado.
3. Ponha `"cenario": "cenario.png"` no projeto.

Como funciona: o que é "parede" é decidido pela **cor** da parede real, não só pelo recorte da pessoa. Blocos escuros ou coloridos fora do recorte (o objeto na mão) ficam sempre na frente, e a sombra real da pessoa é passada para a parede nova. O cenário entra com o divisor do trecho 1 e sai no divisor final.

## O que aprendemos fazendo o vídeo original (não repetir os erros)

- **A contagem é o gancho.** Nada de efeito que apareça sem ser contado: quem assiste fica em dúvida se perdeu algum. Efeitos extras entram como melhoria de um efeito contado (o zoom virou "zoom digital") ou como transição.
- **Trecho sem fala com mais de ~1 s parece vazio.** Acelere a parte muda (`"rampa": [de, até, velocidade]` no trecho) e cubra a passagem com transição e som. No trecho 7 isso já é automático.
- **Trocar a parede só pelo recorte dá falhas** e o objeto na mão some. Por isso a chave é pela cor da parede, com proteção de objetos. Uma parede "pintada" por máscara foi reprovada.
- **Os textos falam com quem assiste** ("você", "sua").
- **Nada de escurecer o vídeo.** O "depois" tem mais cor e contraste, não menos luz.
- **HDR do iPhone continua HDR**: tudo é composto no sinal HLG e exportado com libx265 e as etiquetas de cor (o videotoolbox perde a etiqueta HLG).
- **Confira a palavra do CTA** antes de entregar: se já existir outro vídeo com a mesma palavra, a resposta automática se confunde.

## Erros comuns

| Sintoma | Causa | Correção |
|---|---|---|
| "A palavra 'x' não está no trecho n" | transcrição escreveu diferente | `palavras` e ajustar `marcas` |
| "Não achei o objeto colorido" | cor errada ou igual à roupa | trocar `objeto.cor` ou passar `hsv` |
| etiqueta ou mira fora do lugar | pessoa em posição diferente do padrão | `geo` no trecho |
| pedaços da parede antiga aparecendo | parede escura ou com textura | usar `"cenario": "luz"` ou manter a parede real |
| objeto transparente com cenário novo | objeto de cor parecida com a parede | objeto de cor mais viva; conferir a folha do objeto |
| palavra do CTA cortada | palavra longa | o balão encolhe a letra até caber; prefira até 8 letras |
