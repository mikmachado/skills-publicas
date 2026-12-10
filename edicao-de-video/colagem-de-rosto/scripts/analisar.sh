#!/bin/bash
# Uso: bash analisar.sh VIDEO PASTA
# Cria a pasta do projeto, acha o rosto em todos os quadros (Vision da Apple) e monta folhas de contato
# (1 quadro por segundo, com o tempo escrito) para escolher as expressoes.
set -e
SK="$(cd "$(dirname "$0")" && pwd)"; VID="$1"; P="$2"
mkdir -p "$P/cache/px" "$P/cache/bin" "$P/analise" "$P/saida"
[ -x "$P/cache/bin/rosto" ] || swiftc -O "$SK/rosto.swift" -o "$P/cache/bin/rosto"
[ -x "$P/cache/bin/seg" ] || swiftc -O "$SK/seg.swift" -o "$P/cache/bin/seg"
VF="fps=30,scale=540:960:force_original_aspect_ratio=increase,crop=540:960"
ffmpeg -v error -y -i "$VID" -vf "$VF" -q:v 3 "$P/cache/px/%05d.jpg"
"$P/cache/bin/rosto" "$P/cache/px" "$P/cache/rosto.json"
python3 -I "$SK/folhas.py" "$P"
echo "video: $VID"; ffprobe -v error -select_streams v:0 -show_entries stream=color_transfer,width,height:format=duration -of compact=p=0 "$VID"
