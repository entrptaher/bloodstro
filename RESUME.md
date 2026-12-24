# Rules for every Bloodstro agent (sessions have been shut down 3 times)

- Commit after every verified step: `git -C /home/ubuntu/dev add <your dirs> && git commit -qm "<area>: <msg>"`. Never `git add -A`.
- Keep your progress file current (path given in your prompt): each item done/partial/todo + the command that proves it.
  On start, READ it first and continue from it. Do not redo finished items.
- Before starting servers, pick a port unique to your agent (given in your prompt) and kill only your own processes by PID.
  Never `pkill -f` a pattern that could match other agents' processes or your own shell.
- Transient Blood store error "source was superseded by a newer owner" = another agent building; retry after a few seconds.
- PATH: `export PATH=$HOME/.blood/bin:$PATH`. Plan: /home/ubuntu/dev/CONTRACT.md. Gaps: append to bloodstro/GAPS.md.
- Nothing faked; every claim has a proving command.

- Git identity is set in repo config (Md. Abu Taher). Never pass --author or change git config.
- CPU: `nice -n 10` for builds, at most ONE blood build at a time per agent. No benchmarks (lead runs them at the end on an idle machine).

## Agents and ownership
| agent | owns | progress file | ports |
|---|---|---|---|
| core-compiler | bloodstro/cli/src/{parse,codegen,gen,css,front,ast}.blood (+ their unit tests) | BACKLOG.md compiler section | 4400-4409 |
| core-runtime | bloodstro/rt, bloodstro/cli/src/{main,build,project,scaffold,islands,util}.blood, cli/fixtures, cli/scripts, workspace.blood, package.lock, STATUS.md | BACKLOG.md runtime section | 4410-4419 |
| content-islands | bloodstro/content, bloodstro/islands, bloodstro-demo/src/islands, demo+twin UI for copy/shortcut (identical in astro-compare/src) | BACKLOG.md content+islands section | 4420-4429 |
| weight | bloodstro/islands, bloodstro-demo | bloodstro/islands/WEIGHT.md | 4420-4429 |
| docs | bloodstro/docs, bloodstro/README.md | bloodstro/docs/PROGRESS.md | 4430-4439 |
| conformance | bloodstro/conformance | bloodstro/conformance/PROGRESS.md | 4440-4459 |
| bench | bench, astro-compare (build config, NOT astro-compare/src) | bench/PROGRESS.md | 4460-4479 (+ nginx 8081) |
| design-site | bloodstro-demo/src + public (styling, layouts, components), astro-compare/src + public, design/site | design/site/PROGRESS.md | 4480-4489 |
| design-brand | design (except design/site), README.md (root), bloodstro/editor/icon* | design/PROGRESS.md | none |
| editor | bloodstro/editor | bloodstro/editor/PROGRESS.md | none |

Cross-agent requests: append to /home/ubuntu/dev/REQUESTS.md as `- [to:<agent>] [from:<agent>] <request>`; each agent reads it at start and between steps and marks handled lines with `DONE:`.
