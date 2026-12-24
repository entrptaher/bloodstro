"""Shared helpers for the compiler_*.py areas (compiler-agent). Not an area itself (leading underscore)."""
import lib


def pin_ports(suites):
    """Gives each site a port of the calling area's private block (lib.next_port; CONF_PORT_OFFSET shifts it)."""
    for s in suites:
        s.site.port = lib.next_port()
    return suites
