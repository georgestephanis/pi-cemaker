#!/bin/bash
# Rebuild, DRC, ERC and export the board: ./export.sh   (same flow as power-monitor/hw/export.sh)
set -euo pipefail
cd "$(dirname "$0")"
PY=${KICAD_PY:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3}
# Two variants: pro (Adafruit/Pololu module footprints) and -budget (generic modules on screw terminals)
for suf in "" -budget; do
  n=pi-ups-mod$suf
  "$PY" build.py ${suf:+budget} 2>&1 | grep -v -e stdpbase -e wxApp
  kicad-cli pcb drc --severity-error --exit-code-violations -o "$n-drc.rpt" "$n.kicad_pcb" >/dev/null || { echo "DRC failed: $n-drc.rpt"; exit 1; }
  rm -f "$n-drc.rpt"
  "$PY" schematic.py "$n.kicad_pcb" 2>&1 | grep -v -e stdpbase -e wxApp -e Debug:   # also checks nets match the board
  kicad-cli sch erc --severity-error --exit-code-violations -o "$n-erc.rpt" "$n.kicad_sch" >/dev/null 2>&1 || { echo "ERC failed: $n-erc.rpt"; exit 1; }
  rm -f "$n-erc.rpt"
  kicad-cli sch export pdf -o "$n-schematic.pdf" "$n.kicad_sch" >/dev/null 2>&1
  rm -rf "gerbers$suf"; mkdir -p "gerbers$suf"
  kicad-cli pcb export gerbers -o "gerbers$suf/" "$n.kicad_pcb" >/dev/null
  kicad-cli pcb export drill -o "gerbers$suf/" "$n.kicad_pcb" >/dev/null
  kicad-cli pcb export pos --format csv --units mm -o "$n-pos.csv" "$n.kicad_pcb" >/dev/null
  rm -f "$n-gerbers.zip"; (cd "gerbers$suf" && zip -q "../$n-gerbers.zip" ./*)
  for s in top bottom; do
    kicad-cli pcb render --side "$s" --width 1600 --height 1600 --quality high -o "render$suf-$s.png" "$n.kicad_pcb" >/dev/null 2>&1
  done
  # One SVG per copper layer (the GND pours would hide the other side): $n-F_Cu.svg, $n-B_Cu.svg
  kicad-cli pcb export svg --mode-multi -l F.Cu,B.Cu --cl Edge.Cuts,F.Silkscreen --page-size-mode 2 --exclude-drawing-sheet --check-zones -o ./ "$n.kicad_pcb" >/dev/null
  echo "ok $n"
done
