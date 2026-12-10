#!/bin/bash
# Uso: bash finalizar.sh PASTA  -> saida/colagem.mp4 (cheio) e saida/colagem-leve.mp4 (para mandar pro celular)
set -e
SK="$(cd "$(dirname "$0")" && pwd)"; P="$(cd "$1" && pwd)"
python3 -I "$SK/montar.py" "$P" eventos cache/eventos.json
python3 -I "$SK/som.py" "$P"
python3 -I "$SK/montar.py" "$P" cache/video.mp4
HDR=$(python3 -c "import json;print(json.load(open('$P/cache/clips/meta.json')).get('_hdr',True))")
if [ "$HDR" = "True" ]; then C="colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc"; CP="-color_primaries bt2020 -color_trc arib-std-b67 -colorspace bt2020nc"
else C="colorprim=bt709:transfer=bt709:colormatrix=bt709"; CP="-color_primaries bt709 -color_trc bt709 -colorspace bt709"; fi
ffmpeg -v error -y -i "$P/cache/video.mp4" -i "$P/cache/som.wav" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -shortest -movflags +faststart "$P/saida/colagem.mp4"
ffmpeg -v error -y -i "$P/cache/video.mp4" -i "$P/cache/som.wav" -map 0:v -map 1:a -c:v libx265 -crf 26 -preset medium -pix_fmt yuv420p10le \
  -x265-params "$C:log-level=error" $CP -tag:v hvc1 -c:a aac -b:a 192k -shortest -movflags +faststart "$P/saida/colagem-leve.mp4"
ls -la "$P/saida/"
