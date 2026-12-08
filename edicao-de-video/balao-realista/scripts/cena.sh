#!/bin/bash
# Renderiza uma cena inteira: vídeo (HDR) + efeitos sonoros + junta.  Rode DENTRO da pasta da cena (com cena.json).
#   bash <skill>/scripts/cena.sh luz|murro|tesoura|sopro|lente [nome-da-saida]
# Saída: <nome>.mov (master HDR HLG, para a montagem) e <nome>-celular.mp4 (para ver no celular).
set -e
SK="$(cd "$(dirname "$0")" && pwd)"
EF=$1; NOME=${2:-$EF}
[ -z "$EF" ] && { echo "uso: cena.sh luz|murro|tesoura|sopro|lente [nome]"; exit 1; }
python3 -I "$SK/$EF.py"
python3 -I "$SK/audio.py" "$EF"
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 video_mudo.mov)
ffmpeg -v error -y -i video_mudo.mov -i audio.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -t "$D" "$NOME.mov"
X="colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc:log-level=error"
ffmpeg -v error -y -i "$NOME.mov" -c:v libx265 -crf 22 -preset medium -tag:v hvc1 -pix_fmt yuv420p10le -x265-params "$X" \
  -color_primaries bt2020 -color_trc arib-std-b67 -colorspace bt2020nc -c:a copy -movflags +faststart "$NOME-celular.mp4"
echo "pronto: $NOME.mov e $NOME-celular.mp4 ($D s)"
