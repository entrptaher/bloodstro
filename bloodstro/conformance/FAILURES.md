# Conformance failures

2 failing of 20. Each entry: repro, expected, actual, suspected file.

## [dev] dev: compile error is reported in the response, server stays up

- Astro behavior: docs.astro.build/en/reference/cli-reference/#astro-dev (dev server refreshes the page when sources change) (error overlay)
- Repro: fixture dev (/tmp/bs-conformance/dev), port 4440
- Expected: error shown, server alive
- Actual: `after a compile error the browser still gets: status 200 body '<!DOCTYPE html><html><head><title>t</title></head><body><p id="v">V2</p></body></html>' (poll result None)`
- Suspected: cli/src/main.blood (dev loop), rt/src/server.blood (dev_events_response)

## [dev] dev: the error response names the file

- Astro behavior: docs.astro.build/en/reference/cli-reference/#astro-dev (dev server refreshes the page when sources change)
- Repro: fixture dev (/tmp/bs-conformance/dev), port 4440
- Expected: index.bstro in the error text
- Actual: `(200, '<!DOCTYPE html><html><head><title>t</title><script>(function(){var id=null,es=new EventSource(\'/_bs/dev\');es.addEventListener(\'build\',function(e){if(id===null){id=e.data}else if(id!==e.data){location.reload()}});es.onerror=function(){};})();</script></head><body><p id="v">V2</p></body></html>')`
- Suspected: cli/src/main.blood (dev loop), rt/src/server.blood (dev_events_response)
