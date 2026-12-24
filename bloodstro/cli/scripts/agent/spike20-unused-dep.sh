#!/bin/bash
# ZERO-GAPS #20 spike (cli/BUILD_PERF.md "#20 spike"); XDG_CACHE_HOME must hold a complete pkgs copy
set -u
export PATH=$HOME/.blood/bin:$PATH XDG_CACHE_HOME=${XDG_CACHE_HOME:-$HOME/.cache/bs-build/swapcache/xdg} BLOOD_JOBS=${BLOOD_JOBS:-2}
S=$HOME/.cache/bs-build/spike
# setup (idempotent): hello (no deps), hello2 (http declared, unused), ws (app + bloodstro rt as a path dep)
if [ ! -d $S/ws/app ]; then
  mkdir -p $S/ws/app/src $S/hello/src $S/hello2/src
  rsync -a --exclude .blood --exclude patches --exclude scripts /data/workspace/dev/bloodstro/rt/ $S/ws/rt/
  printf 'Workspace {\n    members: ["rt", "app"]\n    grants: [\n        Grant { via: ["http", "schedule"], caps: [.Clock] }\n        Grant { via: ["http", "tls"], caps: [.Fs] }\n        Grant { via: ["http", "tls.io"], caps: [.Fs, .Net] }\n    ]\n}\n' > $S/ws/workspace.blood
  printf 'Package {\n    name: "app"\n    entry: "app.main"\n    src: "src"\n    ffi: Ffi {}\n    deps: [\n        Dep { name: "bloodstro.rt", source: .Path { path: "../rt" }, caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler], allow_ffi: true }\n        Dep { name: "http", source: .Blood, caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler] }\n    ]\n}\n' > $S/ws/app/package.blood
  printf 'namespace app\n\npub fn main() -> u8 {\n    if bloodstro.rt.parse_ipv4("10.1.2.3") is .Some(_) { 0 } else { 1 }\n}\n' > $S/ws/app/src/main.blood
  printf 'Package {\n    name: "hello"\n    entry: "hello.main"\n    src: "src"\n}\n' > $S/hello/package.blood
  printf 'namespace hello\n\nfn parse_ipv4(s: str) -> Option<u32> {\n    let parts = s.split(".")\n    if parts.len() != 4 { return .None }\n    let v: u64 = 0\n    for p in parts {\n        let n = std.num.parse_u64(p) ?? 1000\n        if n > 255 || p.is_empty() { return .None }\n        v = v * 256 + n\n    }\n    .Some(v.to_u32())\n}\n\npub fn main() -> u8 {\n    if parse_ipv4("10.1.2.3") is .Some(_) { 0 } else { 1 }\n}\n' > $S/hello/src/main.blood
  sed 's/namespace hello/namespace hello2/' $S/hello/src/main.blood > $S/hello2/src/main.blood
  printf 'Package {\n    name: "hello2"\n    entry: "hello2.main"\n    src: "src"\n    deps: [\n        Dep { name: "http", source: .Blood, caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler] }\n    ]\n    grants: [\n        Grant { via: ["http", "schedule"], caps: [.Clock] }\n        Grant { via: ["http", "tls"], caps: [.Fs] }\n        Grant { via: ["http", "tls.io"], caps: [.Fs, .Net] }\n    ]\n}\n' > $S/hello2/package.blood
  cp /data/workspace/dev/bloodstro/package.lock $S/ws/; cp /data/workspace/dev/bloodstro/package.lock $S/hello2/
  (cd $S/ws && blood pkg lock --offline) && (cd $S/hello2 && blood pkg lock --offline)
fi
m() { local o; o=$( { cd "$2" && /usr/bin/time -f 'TIME %e %U %S %M' blood --db "$4" --self-profile-json build "$3" -o "$S/out.bin" > "$S/prof.json"; } 2>&1 )
  local st; st=$(python3 - "$S/prof.json" "$o" <<'P'
import json,sys
t=open(sys.argv[1]).read()+sys.argv[2]
i=t.find('{"profile"')
if i<0: print("noprof"); sys.exit()
d=json.JSONDecoder().raw_decode(t[i:])[0]
print(" ".join("%s:%+dMB" % (s['stage'], s.get('rss_delta_bytes',0)>>20) for s in d['stages'] if abs(s.get('rss_delta_bytes',0))>>20 >= 8))
P
)
  echo "$1 | $(echo "$o" | grep '^TIME' | tail -1 | awk '{printf "wall %ss cpu %.2fs peak %d MB", $2, $3+$4, $5/1024}') | $st"; echo "$o" | grep -i "^error" | head -3; }
rm -rf $S/db-h2
m "hello2 (unused http dep) cold" $S/hello2 hello2.main $S/db-h2
printf 'namespace hello2\n\npub struct Page { title: str }\npub fn t(p: Page) -> str { p.title }\n' > $S/hello2/src/extra.blood
sed -i 's/    if parse_ipv4/    let _ = t(Page { title: "x" })\n    if parse_ipv4/' $S/hello2/src/main.blood
m "hello2: new file with a struct" $S/hello2 hello2.main $S/db-h2
rm $S/hello2/src/extra.blood; sed -i '/let _ = t(Page/d' $S/hello2/src/main.blood
