-- wrk script. env BENCH_PATHS = comma separated paths, requested round-robin per thread (one path = single-route test).
-- Prints one line "BENCHJSON {...}" from done(): totals, latency percentiles, per-class status counts.
local paths, reqs = {}, {}
for p in string.gmatch(os.getenv("BENCH_PATHS") or "/", "[^,]+") do paths[#paths + 1] = p end
function init(args)
  for i, p in ipairs(paths) do reqs[i] = wrk.format("GET", p) end
end
local counter = 0
c2xx, c3xx, c4xx, c5xx, cother = 0, 0, 0, 0, 0
local threads = {}
function setup(thread) threads[#threads + 1] = thread end
function request()
  counter = counter + 1
  return reqs[(counter % #reqs) + 1]
end
function response(status, headers, body)
  if status >= 200 and status < 300 then c2xx = c2xx + 1
  elseif status < 400 then c3xx = c3xx + 1
  elseif status < 500 then c4xx = c4xx + 1
  elseif status < 600 then c5xx = c5xx + 1
  else cother = cother + 1 end
end
function done(summary, latency, requests)
  local t = {c2xx = 0, c3xx = 0, c4xx = 0, c5xx = 0, cother = 0}
  for _, th in ipairs(threads) do
    for k, _ in pairs(t) do t[k] = t[k] + th:get(k) end
  end
  local e = summary.errors
  io.write(string.format(
    'BENCHJSON {"requests":%d,"bytes":%d,"duration_us":%d,"c2xx":%d,"c3xx":%d,"c4xx":%d,"c5xx":%d,"cother":%d,' ..
    '"err_connect":%d,"err_read":%d,"err_write":%d,"err_status":%d,"err_timeout":%d,' ..
    '"lat_min":%d,"lat_max":%d,"lat_mean":%.1f,"lat_stdev":%.1f,"p50":%d,"p75":%d,"p90":%d,"p99":%d,"p999":%d}\n',
    summary.requests, summary.bytes, summary.duration, t.c2xx, t.c3xx, t.c4xx, t.c5xx, t.cother,
    e.connect, e.read, e.write, e.status, e.timeout,
    latency.min, latency.max, latency.mean, latency.stdev,
    latency:percentile(50), latency:percentile(75), latency:percentile(90), latency:percentile(99), latency:percentile(99.9)))
end
