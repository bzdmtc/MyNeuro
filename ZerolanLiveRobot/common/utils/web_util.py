import ipaddress
import socket


def get_local_ip(ipv6=False) -> str | None:
    """Return the primary local IP address.

    This used to depend on `netifaces`, which has no cp311 Windows wheel and
    requires MSVC to build. The UDP-connect trick is enough for the use cases
    in this project (showing a connectable address to local clients).
    """
    if ipv6:
        try:
            infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET6)
            for info in infos:
                addr = info[4][0].split('%')[0]
                if not addr.startswith('::1'):
                    return f"[{addr}]"
        except OSError:
            pass
        return None

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # Does not send packets; only asks the OS which interface would be used.
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def is_ipv6(host: str) -> bool:
    """Check if the given host string is an IPv6 address."""
    if not host:
        return False

    # Remove brackets if present (common in URLs like [::1])
    host_clean = host.strip('[]')

    try:
        addr = ipaddress.ip_address(host_clean)
        return isinstance(addr, ipaddress.IPv6Address)
    except ValueError:
        return False
