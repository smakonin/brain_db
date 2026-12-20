"""Add one include to a simple, single-host Nginx server block."""

import re
from pathlib import Path

SNIPPET = Path("/etc/nginx/snippets/brainvis.conf")
INCLUDE = f"include {SNIPPET};"
STAMP = "# Managed by the BrainVis installer"
HOST = r"(?=.{1,253}$)[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)*"


def new_site(host):
    if not re.fullmatch(HOST, host):
        raise ValueError("Use one DNS hostname without a port or path")
    return f"""{STAMP}
server {{
    listen 80;
    listen [::]:80;
    server_name {host};
    {INCLUDE}
    location / {{ return 404; }}
}}
"""


def prepare(content):
    """Deliberately support a narrow syntax. Leave complex sites to the operator."""
    bare = re.sub(r"(?m)#.*$", "", content)
    if (
        not re.fullmatch(r"\s*server\s*\{.*\}\s*", bare, re.S)
        or len(re.findall(r"\bserver\s*\{", bare)) != 1
    ):
        raise ValueError("Choose a file containing exactly one HTTP server block")
    names = re.findall(r"(?m)^\s*server_name\s+([^;]+);", bare)
    if len(names) != 1 or not re.fullmatch(HOST, names[0].strip()):
        raise ValueError("Expected one plain DNS name on a server_name line")
    host = names[0].strip()
    if "/brainvis" in bare.replace(INCLUDE, "").lower() or bare.count(INCLUDE) > 1:
        raise ValueError("Conflicting BrainVis route. Review the site manually.")
    if re.search(r"\binclude\s", bare.replace(INCLUDE, "")):
        raise ValueError("Other includes present. Use the manual configuration instructions.")
    listens = re.findall(r"(?m)^[ \t]*listen\s+([^;]+);", bare)
    if (
        not listens
        or len(listens) != len(re.findall(r"\blisten\s", bare))
        or not all(s.strip() in ("80", "[::]:80", "0.0.0.0:80") for s in listens)
    ):
        raise ValueError("Automatic setup supports plain port 80. Use manual instructions for TLS.")
    if INCLUDE not in content:
        line = re.compile(
            r"(?m)^([ \t]*)server_name[ \t]+" + re.escape(host) + r"[ \t]*;[ \t]*(?:#.*)?$"
        )
        content, edits = line.subn(lambda m: m[0] + "\n" + m[1] + INCLUDE, content)
        if edits != 1:
            raise ValueError("Use a server_name directive on a separate line")
    if not re.search(r"(?m)^\s*" + re.escape(INCLUDE) + r"\s*$", content):
        raise ValueError("Expected the BrainVis include on its own line")
    return host, content


def test_config(content, snippet, root, port, backend):
    """Redirect both listeners to a private loopback-only test environment."""
    _, content = prepare(content)
    content = re.sub(r"(?m)^[ \t]*listen[ \t]+[^;\n]+;", "", content)
    content = re.sub(
        r"server\s*\{", lambda m: m[0] + f"\n    listen 127.0.0.1:{port};", content, count=1
    )
    content = content.replace(INCLUDE, snippet.replace("127.0.0.1:8975", f"127.0.0.1:{backend}"))
    return f"""pid {root}/nginx.pid;
error_log stderr;
daemon off;
events {{ worker_connections 128; }}
http {{
    access_log off;
    client_body_temp_path {root}/body;
    proxy_temp_path {root}/proxy;
    fastcgi_temp_path {root}/fastcgi;
    uwsgi_temp_path {root}/uwsgi;
    scgi_temp_path {root}/scgi;
    {content}
}}
"""
