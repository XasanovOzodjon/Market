import ipaddress


def get_client_ip(request) -> str | None:
    """So'rovning IP manzilini xavfsiz aniqlaydi."""
    if request is None:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    candidate = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR", "").strip()
    if not candidate:
        return None
    try:
        ipaddress.ip_address(candidate)
        return candidate
    except ValueError:
        return None


def is_ip_allowed(ip: str | None, allowed_list: list[str] | tuple[str, ...]) -> bool:
    """Bo'sh ro'yxat bo'lsa hamma IP ga ruxsat beriladi. CIDR ham qo'llab-quvvatlanadi."""
    cleaned = [entry.strip() for entry in (allowed_list or []) if entry and entry.strip()]
    if not cleaned:
        return True
    if not ip:
        return False
    try:
        client_addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    for entry in cleaned:
        try:
            if "/" in entry:
                if client_addr in ipaddress.ip_network(entry, strict=False):
                    return True
            elif client_addr == ipaddress.ip_address(entry):
                return True
        except ValueError:
            continue
    return False


def strip_port(host: str) -> str:
    host = (host or "").strip().lower()
    if host.startswith("["):
        # IPv6 literal: [::1]:8000
        end = host.find("]")
        return host[: end + 1] if end != -1 else host
    if ":" in host:
        return host.split(":", 1)[0]
    return host
