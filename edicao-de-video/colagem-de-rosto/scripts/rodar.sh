#!/bin/bash
# Uso: bash rodar.sh PASTA [previa]
# Recorta os trechos, segmenta a pessoa, gera previa; sem "previa" faz tambem o render, o som e junta tudo.
set -e
SK="$(cd "$(dirname "$0")" && pwd)"; P="$(cd "$1" && pwd)"
python3 -I "$SK/recortar.py" "$P"
rm -rf "$P/cache/seg_out"; mkdir -p "$P/cache/seg_out"; "$P/cache/bin/seg" "$P/cache/seg_in" "$P/cache/seg_out"
python3 -I "$SK/montar.py" "$P" quadros 10,30,44,45,60,75,90,120,150,166,190,215,250,300,340,382,400,420,460 analise/previa.jpg
echo "previa: $P/analise/previa.jpg"
[ "$2" = "previa" ] && exit 0
bash "$SK/finalizar.sh" "$P"
