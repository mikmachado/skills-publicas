#!/bin/bash
# Uso: bash finalizar.sh PASTA  -> PASTA/saida/7-efeitos.mp4 (para postar) e 7-efeitos-celular.mp4 (leve)
set -e
SK="$(cd "$(dirname "$0")" && pwd)"; P="$(cd "$1" && pwd)"; mkdir -p "$P/saida"
python3 -I "$SK/sete.py" "$P" render
python3 -I "$SK/som.py" "$P"
HDR=$(python3 -c "import json;print(json.load(open('$P/cache/meta.json'))['hdr'])")
if [ "$HDR" = "True" ]; then X="colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc"; CP="-color_primaries bt2020 -color_trc arib-std-b67 -colorspace bt2020nc"; PF=yuv420p10le
else X="colorprim=bt709:transfer=bt709:colormatrix=bt709"; CP="-color_primaries bt709 -color_trc bt709 -colorspace bt709"; PF=yuv420p; fi
for V in "7M:7-efeitos" "4.5M:7-efeitos-celular"; do
  ffmpeg -v error -y -i "$P/cache/video.mov" -i "$P/cache/audio.wav" -map 0:v -map 1:a -c:v libx265 -preset medium -b:v "${V%%:*}" -pix_fmt $PF \
    -tag:v hvc1 -x265-params "$X:range=limited:log-level=error" $CP -c:a aac -b:a 192k -shortest -movflags +faststart "$P/saida/${V##*:}.mp4"
done
ls -la "$P/saida/"
