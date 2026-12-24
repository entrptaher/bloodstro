#!/usr/bin/env bash
# Copies the design system (tokens, components, fonts) into cli/assets/design: the starter template and the dev error overlay use it.
set -eu
FW=$(cd "$(dirname "$0")/../.." && pwd)
D="$FW/../design"
mkdir -p "$FW/cli/assets/design/fonts"
cp "$D/tokens.css" "$D/components.css" "$FW/cli/assets/design/"
cp "$D"/fonts/*.woff2 "$D"/fonts/fonts.css "$D"/fonts/OFL-*.txt "$FW/cli/assets/design/fonts/"
