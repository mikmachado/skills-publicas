#!/bin/bash
# Uso: bash folha.sh PASTA  -> PASTA/ver/folha.jpg (vídeo inteiro) e folha-objeto.jpg (trecho do objeto e travessia, 12 quadros/s)
set -e
P="$(cd "$1" && pwd)"; V="$P/saida/7-efeitos.mp4"; mkdir -p "$P/ver"
HDR=$(python3 -c "import json;print(json.load(open('$P/cache/meta.json'))['hdr'])")
if [ "$HDR" = "True" ]; then F="zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,"; else F=""; fi
T=$(python3 -c "import json;d=json.load(open('$P/cache/tempos.json'));print(d['7'], d['8']-d['7']+1.2)")
ffmpeg -v error -y -i "$V" -vf "fps=1.5,${F}scale=216:-1,tile=13x4" -frames:v 1 -q:v 3 "$P/ver/folha.jpg"
ffmpeg -v error -y -ss ${T% *} -t ${T#* } -i "$V" -vf "fps=12,${F}scale=180:-1,tile=14x5" -frames:v 1 -q:v 3 "$P/ver/folha-objeto.jpg"
ls "$P/ver/folha.jpg" "$P/ver/folha-objeto.jpg"
