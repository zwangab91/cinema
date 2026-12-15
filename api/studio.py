"""Vercel function: the cinema studio site's API (studio/webapp/hosted.py).

vercel.json rewrites every /api/<path> request here; the pages (studio/ui, built into studio/ui/dist/studio/, which /
opens) are served by Vercel behind middleware.ts. The API uses Python's standard library only (api/requirements.txt
is empty on purpose).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from studio.webapp.hosted import HostedHandler  # noqa: E402


class handler(HostedHandler):  # Vercel's Python runtime serves a BaseHTTPRequestHandler subclass named `handler`
    pass
