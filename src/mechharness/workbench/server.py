"""Loopback-only HTTP entry point for the offline dashboard."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from urllib.parse import parse_qs, urlsplit

from .data import Data
from .paths import OutsideRoot

STATIC = {"app.css": "text/css; charset=utf-8", "app.js": "text/javascript; charset=utf-8",
          "viewer.js": "text/javascript; charset=utf-8", "boot.js": "text/javascript; charset=utf-8"}
POLICY = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; "
          "img-src 'self' blob:; media-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")


def make_server(repository, projects, port: int) -> ThreadingHTTPServer:
    data = Data(repository, projects)
    package = files(__package__)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def respond(self, status: int, content_type: str, body: bytes, keep=False):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            # A versioned address names one state of a file, so the browser may keep it.
            self.send_header("Cache-Control", "private, max-age=31536000, immutable" if keep else "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", POLICY)
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

        def media(self, path, content_type: str, keep=False):
            from .deliverables import byte_range

            size = path.stat().st_size
            try:
                span = byte_range(self.headers.get("Range"), size)
            except ValueError:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            start, end = span if span else (0, size - 1)
            self.send_response(206 if span else 200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(max(end - start + 1, 0)))
            self.send_header("Accept-Ranges", "bytes")
            if span:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Cache-Control", "private, max-age=31536000, immutable" if keep else "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            try:
                with path.open("rb") as stream:
                    stream.seek(start)
                    left = end - start + 1
                    while left > 0:
                        block = stream.read(min(262144, left))
                        if not block:
                            break
                        self.wfile.write(block)
                        left -= len(block)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

        def json(self, payload: dict, status=200):
            self.respond(status, "application/json; charset=utf-8",
                         json.dumps(payload, ensure_ascii=False).encode("utf-8"))

        def do_GET(self):
            host = self.headers.get("Host", "").lower()
            address = self.server.server_port
            if host not in {"127.0.0.1", "localhost", f"127.0.0.1:{address}", f"localhost:{address}"}:
                self.json({"error": "请通过本机地址打开工作台"}, 403)
                return
            try:
                target = urlsplit(self.path)
                if target.path == "/":
                    self.respond(200, "text/html; charset=utf-8", package.joinpath("index.html").read_bytes())
                    return
                params = parse_qs(target.query, max_num_fields=16)

                def get(key):
                    return params.get(key, [""])[0]

                keep = bool(get("v"))
                if target.path == "/favicon.ico":
                    self.respond(204, "image/x-icon", b"")
                    return
                if target.path.startswith("/static/"):
                    name = target.path.removeprefix("/static/")
                    if name not in STATIC:
                        raise FileNotFoundError("找不到页面")
                    self.respond(200, STATIC[name], package.joinpath("static", name).read_bytes())
                    return
                if target.path == "/file":
                    self.media(*data.media(get("project"), get("path")), keep=keep)
                    return
                if target.path == "/thumb":
                    from . import observe

                    width = get("w")
                    if not width.isascii() or not width.isdecimal():
                        raise ValueError
                    self.media(*observe.thumbnail(data.project(get("project")), get("path"), int(width)), keep=keep)
                    return
                if target.path == "/scene/mesh":
                    from . import observe

                    self.media(observe.scene_mesh(data.project(get("project")), get("scene"), get("mesh")),
                               "model/stl", keep=keep)
                    return
                if target.path == "/scene/animation":
                    from . import observe

                    self.respond(200, "application/octet-stream",
                                 observe.scene_animation(data.project(get("project")), get("scene")), keep=keep)
                    return
                routes = {
                    "/api/deliverables": data.deliverables,
                    "/api/projects": data.project_list,
                    "/api/runs": data.run_list,
                    "/api/run": lambda: data.run(get("project"), get("id")),
                    "/api/library": lambda: data.library(get("q"), get("tier")),
                    "/api/entry": lambda: data.entry(get("id")),
                    "/api/lessons": lambda: data.lessons(get("q")),
                    "/api/proposals": data.proposals,
                    "/api/document": lambda: data.document(get("project"), get("path")),
                    "/api/observe": lambda: data.observe(get("project")),
                    "/api/references": lambda: data.references(get("project")),
                    "/api/timeline": lambda: data.timeline(get("project"), get("since"), get("until")),
                    "/api/scene": lambda: data.scene(get("project"), get("scene")),
                    "/api/demos": data.demos,
                    "/api/videos": lambda: data.videos(get("project")),
                }
                handler = routes.get(target.path)
                if handler is None:
                    raise FileNotFoundError("找不到页面")
                self.json(handler())
            except OutsideRoot as exc:
                self.json({"error": str(exc)}, 403)
            except FileNotFoundError as exc:
                self.json({"error": exc.args[0] if exc.filename is None else "找不到所需的文件"}, 404)
            except ValueError:
                self.json({"error": "请求参数或数据格式无效"}, 400)
            except OSError:
                self.json({"error": "无法读取本地数据"}, 500)

        def do_POST(self):
            self.json({"error": "网页为只读，请用命令行派发任务"}, 405)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
