# Guia: 7 efeitos contados na tela

Um Reels falado de uns 34 segundos em que a edição é o próprio assunto. Você diz que a diferença entre o vídeo que a pessoa pula e o que ela assiste até o final são 7 efeitos, e cada efeito acontece na hora em que você fala dele. Um contador no topo mostra em qual efeito o vídeo está.

![](imagens/00.jpg)

- **Você não precisa de app de edição.** O Claude edita tudo com código, a partir das suas gravações.
- **Sem música.** O vídeo sai com a sua voz e efeitos sonoros; a trilha você escolhe ao postar.
- **Vídeo do iPhone continua em HDR.**

## Os 7 efeitos

| Nº | Efeito | O que acontece |
| --- | --- | --- |
| 1 | Congelar + etiquetas | O vídeo começa cru, congela e ganha "sem título", "sem nada", "sem legenda". |
| 2 | Antes / depois | Um divisor atravessa a tela. Do lado "depois" entram a cor, o cenário novo e um título gigante atrás de você. |
| 3 | Zoom digital | Tela de câmera com REC e mira no rosto. O zoom sobe para 1.5x e 2.0x na palavra certa. |
| 4 | Texto atrás | Uma faixa de texto corre por trás de você. |
| 5 | Posts em órbita | As capas dos seus posts giram em volta do corpo. |
| 6 | Etiqueta que segue | Uma etiqueta fica presa no objeto que você mexe. No fim, a câmera atravessa o objeto. |
| 7 | Balão de comentário | Um balão digita a palavra do seu CTA, e o vídeo volta ao começo para o loop. |

| | |
| --- | --- |
| ![](imagens/p1.jpg) Começo cru e o congelado com etiquetas. | ![](imagens/p2.jpg) Texto no peito: PULA x ASSISTE ATÉ O FINAL. |
| ![](imagens/p3.jpg) "7 efeitos" e "você já viu 2", com miniaturas. | ![](imagens/p4.jpg) Zoom digital e texto atrás. |
| ![](imagens/p5.jpg) Posts em órbita e a etiqueta no objeto. | ![](imagens/p6.jpg) A câmera atravessa o objeto e chega no balão. |

## Como gravar

- **Celular parado no tripé**, na vertical, você de frente, da cintura para cima.
- **Deixe espaço acima da cabeça.** O contador e o balão aparecem lá.
- **Parede clara e lisa atrás.** É o que permite trocar o cenário sem falhas.
- **Roupa escura**, ou de cor bem diferente da parede. Parte do texto fica no seu peito.
- **Um objeto de cor viva** para o efeito 6: caneca, garrafa, livro. A cor não pode existir na sua roupa nem no fundo.
- **Uma frase por vez**, com meio segundo parada antes e depois. Pode gravar em vários takes.

### O roteiro

Grave estas 9 frases. Você pode adaptar as palavras, desde que cada frase tenha os mesmos momentos.

| Nº | Fala | O que fazer |
| --- | --- | --- |
| 1 | Pare. Olhe bem esse vídeo. | Mão de "pare" para a câmera. Fique parada no fim: é esse quadro que congela. |
| 2 | Você ia passar direto, né? | Mãos para baixo, tom de conversa. |
| 3 | A diferença entre o vídeo que você pula e o que você assiste até o final são sete efeitos. | No "sete", mostre 7 com os dedos. |
| 4 | E você já viu dois. | Sorria. Mãos para baixo. |
| 5 | Três. O zoom na palavra certa. | Rosto no centro. Sorria no "certa". |
| 6 | Quatro. O texto passando atrás de você. | Pode apontar para trás com o polegar. |
| 7 | Cinco. Seus posts girando em sua volta. | Braços perto do corpo; os posts giram na altura do peito. |
| 8 | Seis. Uma etiqueta que segue a sua mão. | Segure o objeto, mexa devagar de um lado para o outro e termine levando até a lente. |
| 9 | E sete é o que faz você comentar. | Aponte para cima com as duas mãos e segure uns 2 segundos. |

## Como pedir a edição

Coloque os vídeos numa pasta e as capas de 3 a 10 posts seus em outra. Depois cole no Claude Code:

```
Edita com a skill efeitos-contados os vídeos da pasta ~/Downloads/7-efeitos.
- O objeto do efeito 6 é uma caneca verde. Etiqueta: SUA CANECA.
- As capas dos meus posts estão em ~/Downloads/capas.
- A palavra do CTA é CANECA, com a linha "e pegue o guia dessa edição".
- A cor de destaque é vermelho, igual à minha blusa.
Me mostra as prévias de cada efeito antes de renderizar.
```

O Claude transcreve as falas, corta cada frase, mostra as prévias e só depois gera o vídeo final. Sai uma versão para postar e uma mais leve para ver no celular.

## O que dá para trocar

| O quê | Exemplo de pedido |
| --- | --- |
| Palavra do CTA | "Troca a palavra do balão para GUIA." |
| Título gigante | "O título atrás de mim é EDIÇÃO." |
| Etiquetas do começo | "As etiquetas são: sem corte, sem ritmo, sem graça." |
| Palavra do zoom | "No zoom, a palavra grande é AQUI." |
| Texto que passa atrás | "A faixa de trás diz OLHA PRA TRÁS." |
| Objeto e etiqueta | "O objeto é uma garrafa azul. Etiqueta: SUA GARRAFA." |
| Cor de destaque | "Usa azul no lugar do vermelho." |
| Nomes dos efeitos | "No contador, chama o efeito 5 de MEUS POSTS." |

## Cenário novo (opcional)

Se a sua parede for sem graça, dá para trocar por outra. O cenário novo entra junto com o divisor do "antes / depois", então vira parte do efeito.

1. Tire um print de um momento do vídeo em que você está parada.
2. Num gerador de imagem (Gemini, por exemplo), peça: "mantenha o enquadramento e troque a parede por painéis brancos com duas arandelas de globo acesas".
3. Peça também **a mesma imagem sem a pessoa**. Fica mais limpo.
4. Mande a imagem para o Claude: "usa essa imagem como cenário".

Pontos de luz atrás de você (arandelas, spots) deixam o cenário mais bonito sem roubar a atenção. O objeto na sua mão e os seus dedos continuam na frente da parede nova.

## Antes de postar

- **Confira a palavra do CTA.** Se você já tem outro vídeo com a mesma palavra, troque. A resposta automática se confunde.
- **Configure a resposta automática** para a palavra nova.
- **Escolha a trilha** na hora de postar. O vídeo sai sem música de propósito.
- **Veja o vídeo uma vez com som.** Os efeitos sonoros marcam cada efeito contado.
