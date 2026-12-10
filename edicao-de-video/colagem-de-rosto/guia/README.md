# Guia: colagem de rosto

Tudo sai de **um vídeo seu fazendo expressões, sem falar**. O Claude escolhe os melhores momentos de cada expressão, alinha todos pelos olhos e monta a colagem.

## As cenas

| | |
|---|---|
| ![](imagens/01.jpg) | **Abertura.** Papel cinza liso. Primeiro aparece um olho, depois o par, e a boca embaixo, cada um com um estalo de papel. O título entra em itálico: é o gancho, uma pergunta para quem assiste. |
| ![](imagens/03.jpg) | **Corte casado.** Os olhos ficam **no mesmo ponto da tela** e a câmera entra no rosto, com um baque grave. A batida começa. |
| ![](imagens/04.jpg) | **A câmera passeia.** A cada batida ela salta: testa, boca, lado. Retângulos de outras expressões trocam por cima do rosto. A tarja laranja diz qual versão de você é aquela. |
| ![](imagens/06.jpg) | **Negativo.** Um flash de 3 quadros com glitch: o momento da tensão na história. |
| ![](imagens/07.jpg) | **Abre.** A câmera abre até a cabeça com papel em volta. Texto pequeno no topo e mais 4 tarjas, uma por expressão. A última é a virada. |
| ![](imagens/09.jpg) | **Final.** A música para seca. O "!" cai, gira e vai para o fim da frase. |
| ![](imagens/10.jpg) | As letras saem do "!" em arco, para a esquerda, e quicam na linha com um clique cada. |
| ![](imagens/11.jpg) | O fundo vira grafite esverdeado com as letras laranja e um baque grave. |

## Os textos

Os textos contam uma história em 4 partes:
1. **gancho**: o título;
2. **identificação**: as 2 primeiras tarjas;
3. **tensão**: o negativo e a 3ª e a 4ª tarjas;
4. **virada**: a última tarja e o final.

Sempre falando com quem assiste: "sua", "você".

Exemplo aprovado (criatividade x algoritmo):
- **Título:** "O que o algoritmo faz / com a sua criatividade?"
- **Tarjas:**
  1. a que desconfia da trend
  2. a que ri do próprio vídeo de 12 views
  3. a que pensa no gancho por 3 horas
  4. a que vê o post flopar
  5. a que segura a ideia "porque não performa"
  6. a que posta mesmo assim
- **Topo:** "criatividade vs. algoritmo"
- **Final:** "ela resiste!"

Outros temas que funcionam com a mesma estrutura:
- **"Sua cara quando…"** (humor), com o final "a cara não mente";
- **"Ninguém tem uma cara só"** (afirmação), com o final "você é muitas".

## Como pedir ao Claude

> "Edita com a skill colagem-de-rosto o vídeo ~/Downloads/expressoes.MOV. Tema: [o seu tema]. Me sugere 3 opções de texto antes."

Depois dá para pedir:
- "a câmera mais perto / mais longe" (zoom dos enquadramentos);
- "mais/menos trocas de pedaços";
- "troca a frase final";
- "sem texto no topo";
- "a música mais baixa".

## O que dá para trocar

Tudo fica no `projeto.json` da pasta do projeto:
- `trechos`: os momentos de cada expressão no vídeo;
- `papeis`: qual expressão vai em cada parte;
- `titulo`, `tarjas`, `topo` e `final`.

A câmera, as cores e a música ficam nos scripts. O `SKILL.md` diz onde mexer em cada uma.
