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

## Agents and ownership (parity round 2; see PARITY_PLAN.md for the exact file lists)
| agent | owns | progress | ports |
|---|---|---|---|
| rt-agent | bloodstro/rt/**, extras wiring into rt, conformance/areas/rt_*.py | PARITY_PLAN.md runtime | 4400-4409 |
| compiler-agent | bloodstro/cli/src/{parse,codegen,gen,css,front,ast}.blood + tests, conformance/areas/compiler_*.py | PARITY_PLAN.md compiler | 4410-4419 |
| content-agent | bloodstro/content/**, extras/src/{img,code}*, conformance/areas/content_*.py | PARITY_PLAN.md content | 4420-4429 |
| build-agent | cli/src/{main,build,project,scaffold,islands,util,post}.blood, cli/scripts, cli/fixtures, workspace.blood, package.lock, STATUS.md, conformance/areas/build_*.py | PARITY_PLAN.md build | 4430-4439 |

Cross-agent requests: append to /home/ubuntu/dev/REQUESTS.md as `- [to:<agent>] [from:<agent>] <request>`; read it at start and between steps; mark handled lines `DONE:`.
Shared-file rule: if your item needs a file another agent owns, post a request with the exact patch; do not edit it.
Test runs: `nice -n 10 bash bloodstro/cli/scripts/test.sh` must stay green before every commit (236 unit + 211 e2e at round start); conformance must stay 449/449 for existing checks.
