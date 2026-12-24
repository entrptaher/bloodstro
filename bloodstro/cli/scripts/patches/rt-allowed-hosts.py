#!/usr/bin/env python3
"""rt side of `bloodstro dev|preview --allowed-hosts` (Vite's server.allowedHosts / preview.allowedHosts, which
Astro 7.5.3 exposes as --allowed-hosts). Idempotent. usage: rt-allowed-hosts.py <bloodstro/rt/src>

Adds RunOpts `--host-check` (the CLI passes it for dev and preview, never for a production server) and
`--allowed-hosts LIST` (comma-separated; `true` allows any host). With the check on, a request whose Host is not an
IP address, `localhost`, a `*.localhost` name or an allowed host (`.example.com` also allows its subdomains) gets
403 like Vite: `Blocked request. This host ("evil.test") is not allowed.`"""
import os, sys

src = sys.argv[1]


def edit(name, pairs):
    p = os.path.join(src, name)
    s = open(p).read()
    for marker, old, new in pairs:
        if marker in s:
            continue
        if old not in s:
            sys.exit("%s: anchor not found: %r" % (name, old[:60]))
        s = s.replace(old, new, 1)
    open(p, "w").write(s)


edit("config.blood", [
    ("pub host_check: bool", "    pub silent: bool = false\n",
     "    pub silent: bool = false\n"
     "    /// `--host-check`: answer 403 to requests for a host that is not allowed (dev and preview, like Vite).\n"
     "    pub host_check: bool = false\n"
     "    /// `--allowed-hosts LIST`: comma-separated extra hosts for `--host-check` (`.example.com` includes subdomains, `true` any).\n"
     "    pub allowed_hosts: str = \"\"\n"),
    ('"--host-check" =>', '            "--silent" => o.silent = true,\n',
     '            "--silent" => o.silent = true,\n'
     '            "--host-check" => o.host_check = true,\n'
     '            "--allowed-hosts" => {\n'
     '                o.allowed_hosts = next\n'
     '                i += 1\n'
     '            },\n'),
])

edit("server.blood", [
    ("fn host_allowed(", "/// Path with percent-escapes decoded when the raw path had any.\n",
     '''/// The host name of a Host header: lower case, without the port; `[...]` for IPv6.
fn host_name(host_header: str) -> str {
    let h = lower(host_header.trim().clone())
    if h.starts_with("[") {
        let i: u64 = 0
        while i < h.len() && h.byte(i) != ']' { i += 1 }
        return if i < h.len() { h[0..i + 1].clone() } else { h.clone() }
    }
    let c: u64 = h.len()
    let i: u64 = 0
    while i < h.len() {
        if h.byte(i) == ':' { c = i }
        i += 1
    }
    h[0..c].clone()
}

/// Vite's host check (server.allowedHosts): IP addresses, `localhost` and `*.localhost` always pass; `allowed` is a
/// comma-separated list where `.example.com` also matches subdomains and `true` matches everything. No Host passes.
pub fn host_allowed(allowed: str, host_header: str) -> bool {
    if host_header.trim().is_empty() || allowed.trim() == "true" { return true }
    let name = host_name(host_header)
    if name.starts_with("[") { return true }
    if parse_ipv4(name.clone()) is .Some(_) { return true }
    if name == "localhost" || name.ends_with(".localhost") { return true }
    for a in allowed.split(",") {
        let t = lower(a.trim().clone())
        if t.is_empty() { continue }
        if t.starts_with(".") {
            if name == t[1..t.len()].clone() || name.ends_with(t.clone()) { return true }
        } else if name == t { return true }
    }
    false
}

/// The 403 for a host `host_allowed` refuses (Vite's wording, with the bloodstro flag).
pub fn blocked_host_response(host_header: str) -> http.Response {
    let name = host_name(host_header)
    http.Response.text(403, "Blocked request. This host (\\"$name\\") is not allowed.\\nTo allow this host, pass `--allowed-hosts $name` to bloodstro dev or preview.")
}

/// Path with percent-escapes decoded when the raw path had any.
'''),
    ("blocked_host_response(header_or", "    let m = req.method()\n    if m == .Options && req.route_id == http.NO_ROUTE {",
     "    if st.opts.host_check && !host_allowed(st.opts.allowed_hosts, header_or(req, \"host\")) {\n"
     "        return .Some(blocked_host_response(header_or(req, \"host\")))\n"
     "    }\n"
     "    let m = req.method()\n    if m == .Options && req.route_id == http.NO_ROUTE {"),
    ("test \"host check like vite\"", "\ntest \"strip base\" {",
     '''
test "host check like vite" {
    assert host_allowed("", "localhost:4321")
    assert host_allowed("", "127.0.0.1:4321")
    assert host_allowed("", "app.localhost")
    assert host_allowed("", "[::1]:4321")
    assert host_allowed("", "")
    assert !host_allowed("", "evil.test")
    assert host_allowed("evil.test", "evil.test:80")
    assert host_allowed(".example.com", "a.example.com")
    assert host_allowed(".example.com", "example.com")
    assert !host_allowed("example.com", "a.example.com")
    assert host_allowed("true", "anything")
    let r = blocked_host_response("evil.test:4321")
    assert r.status == 403
}

test "strip base" {'''),
])
print("rt allowed-hosts patch applied to", src)
