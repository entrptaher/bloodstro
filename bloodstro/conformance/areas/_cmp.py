"""Shared helpers for the compiler_*.py areas (compiler-agent). Not an area itself (leading underscore)."""
import itertools

PORTS = itertools.cycle(range(4410, 4420))


def pin_ports(suites):
    """Compiler-agent's port range is 4410-4419 (RESUME.md)."""
    for s in suites:
        s.site.port = next(PORTS)
    return suites
