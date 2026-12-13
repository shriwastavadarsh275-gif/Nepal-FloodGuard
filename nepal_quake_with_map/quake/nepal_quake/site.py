"""Local-domain helpers: friendly addresses like http://nepalquake.test for the website.

Three ways to get a local domain (no internet or DNS server needed):
  * *.localhost  (e.g. nepalquake.localhost): Chrome, Edge and Firefox resolve it to your own computer automatically.
  * a name in your hosts file (e.g. nepalquake.test): works in every browser; needs one admin command, printed below.
  * 0.0.0.0 + your LAN address: lets phones/laptops on the same wifi open the site.
Avoid ending in .local: macOS treats it as mDNS and can add multi-second delays.
"""
import socket
import sys

DEFAULT_DOMAIN = "nepalquake.localhost"


def site_url(host: str, port: int, domain: str | None = None) -> str:
    name = domain or host
    return f"http://{name}" + ("" if port == 80 else f":{port}") + "/"


def resolves_locally(domain: str) -> bool:
    """True if `domain` already points at this computer (loopback)."""
    if domain == "localhost" or domain.endswith(".localhost"):
        return True                      # browsers resolve these themselves
    try:
        return socket.gethostbyname(domain).startswith("127.")
    except OSError:
        return False


def hosts_help(domain: str) -> str:
    line = f"127.0.0.1 {domain}"
    if sys.platform.startswith("win"):
        cmd = f'Add-Content C:\\\\Windows\\\\System32\\\\drivers\\\\etc\\\\hosts "{line}"   (run PowerShell as Administrator)'
    else:
        cmd = f'echo "{line}" | sudo tee -a /etc/hosts'
    return (f"'{domain}' does not point to this computer yet. Add it once with:\n    {cmd}\n"
            f"  or use a name ending in .localhost (e.g. {DEFAULT_DOMAIN}), which needs no setup in Chrome, Edge and Firefox.")


def lan_ip() -> str | None:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))     # no packet is sent; picks the outgoing interface
        ip = s.getsockname()[0]
        s.close()
        return None if ip.startswith("127.") else ip
    except OSError:
        return None


def describe(host: str, port: int, domain: str | None, say=print):
    """Print the addresses the site can be opened at, plus any one-time setup the domain needs."""
    if domain:
        say(f"  Website address : {site_url(host, port, domain)}")
        if not resolves_locally(domain):
            say("  " + hosts_help(domain).replace("\n", "\n  "))
    else:
        say(f"  Website address : {site_url(host, port)}")
    if host in ("0.0.0.0", "::"):
        ip = lan_ip()
        if ip:
            say(f"  On your network : {site_url(ip, port)}   (other devices on the same wifi)")
    if port == 80 and not sys.platform.startswith("win"):
        say("  (port 80 usually needs admin rights: if it fails, run with sudo or use --port 8000)")
