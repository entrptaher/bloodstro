#!/bin/bash
# Installs Blood 0.0.22 into a private home (~/.cache/bs-build/blood-next/home) without touching ~/.blood or
# ~/.cache/blood: download + SHA-256 check, the toolchain layout of ~/.blood, links to the real .npm/.local/bs-build,
# a private .cache/blood with the packages of ~/.cache/blood. Then: `. env.sh` (here) before blood/bloodstro commands.
set -eu
N=$HOME/.cache/bs-build/blood-next; H=$N/home; V=0.0.22
SHA=f2189452575967f00d754e8a9c67dc6a915f9d8e8110b65514dcf52547e20b7b
mkdir -p $N/dl $H/.blood/toolchains/v$V $H/.blood/bin $H/.cache/bloodstro $H/.cache/blood
F=$N/dl/blood-$V-linux-x86_64.tar.gz
[ -f $F ] || curl -fsSL --max-time 600 -o $F https://github.com/anomalyco/blood/releases/download/v$V/blood-$V-linux-x86_64.tar.gz
echo "$SHA  $F" | sha256sum -c -
tar xzf $F -C $H/.blood/toolchains/v$V
ln -sfn toolchains/v$V $H/.blood/default; ln -sf ../default/blood $H/.blood/bin/blood; ln -sf ../default/blood-dev $H/.blood/bin/blood-dev
ln -sfn $HOME/.npm $H/.npm; ln -sfn $HOME/.local $H/.local; ln -sfn $HOME/.cache/bs-build $H/.cache/bs-build
rsync -a --exclude '.*blood-tmp-*' $HOME/.cache/blood/pkgs $H/.cache/blood/
cp "$(dirname "$0")/env.sh" $N/env.sh
HOME=$H $H/.blood/bin/blood --version
