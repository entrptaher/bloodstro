#!/usr/bin/env bash
# ops/visual.sh [step ...]   the visual phase (runbook: ops/VISUAL.md). Lead only, once code has settled.
# steps (default: areas): areas | shots | lh4 | lh-all   One step at a time; one headless Chromium at a time (flock on $VIS_DIR/browser.lock).
# env: CONF_PORT_OFFSET (default 9000), CONF_RUN_ID (default visual-<time>), VIS_AREAS (override the area list), NOBUILD (default 1: reuse
#      conformance/out/bloodstro; set NOBUILD= to rebuild the CLI first), BS_BROWSER_MAX_MB (per probe RSS cap, default 3072).
set -u
export PATH=$HOME/.bun/bin:$HOME/.local/bin:$HOME/.blood/bin:$PATH BLOOD_CACHE_MAX_GB=40 BS_VISUAL=1
D=/home/ubuntu/dev; cd $D
VIS_DIR=${VIS_DIR:-$HOME/.cache/bs-visual}; mkdir -p "$VIS_DIR/logs" "$VIS_DIR/lh"
export CONF_PORT_OFFSET=${CONF_PORT_OFFSET:-9000} NOBUILD=${NOBUILD-1}
unset DISPLAY WAYLAND_DISPLAY
# browser areas, cheapest first (fixtures only), then the demo areas (each builds both twins)
AREAS=${VIS_AREAS:-"compiler_islands compiler_transition build_island_api build_dev_hmr build_ecosystem build_frameworks demo_theme demo_island demo_scripts demo_history demo_transitions demo_directives demo_docs demo_actions demo_cache demo_cookies demo_guestbook demo_frameworks demo_design demo_lighthouse"}
steps=("$@"); [ ${#steps[@]} -gt 0 ] || steps=(areas)
for st in "${steps[@]}"; do
  case $st in
  areas)
    for a in $AREAS; do
      echo "== $a $(date +%T)"
      CONF_RUN_ID=visual-$a-$(date +%H%M%S) ONLY=$a /usr/bin/time -f "$a: %e s, max RSS %M KB" \
        BS_TIMEOUT=${BS_TIMEOUT:-3000} $D/ops/bsrun bash bloodstro/conformance/run.sh >"$VIS_DIR/logs/$a.log" 2>&1
      grep -E "^(PASS|FAIL|SKIP) \[$a\]|^== " "$VIS_DIR/logs/$a.log" | cut -c1-200; tail -1 "$VIS_DIR/logs/$a.log"
    done ;;
  shots)  flock "$VIS_DIR/browser.lock" env BS_DEMO_PORT=4480 bash bloodstro-demo/scripts/parity/shots-all.sh 2>&1 | tee "$VIS_DIR/logs/shots.log" ;;
  lh4)    # 4 pages, Bloodstro on 4480, Astro twin on 4481 (design/scripts/serve.sh serves ~/.cache/bs-design builds)
    design/scripts/serve.sh start
    for side in "bs 4480" "astro 4481"; do set -- $side
      flock "$VIS_DIR/browser.lock" node design/scripts/lh4.mjs http://127.0.0.1:$2 /,/blog/islands-explained,/showcase,/docs 2>&1 | tee "$VIS_DIR/lh/lh4-$1.txt"
    done; design/scripts/serve.sh stop ;;
  lh-all) BS_TIMEOUT=${BS_TIMEOUT:-7500} $D/ops/bsrun env CONF_RUN_ID=visual-lh-$(date +%H%M%S) ONLY=demo_lighthouse NOBUILD=1 bash bloodstro/conformance/run.sh >"$VIS_DIR/logs/demo_lighthouse.log" 2>&1; tail -8 "$VIS_DIR/logs/demo_lighthouse.log" ;;
  *) echo "unknown step $st" >&2; exit 2 ;;
  esac
done
