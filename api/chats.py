"""Vercel function: /api/chats"""
import os
import sys
from http.server import BaseHTTPRequestHandler

# project root (where backend.py is) must be importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import serve  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        serve(self, "chats")

    def do_PUT(self):
        serve(self, "chats")
