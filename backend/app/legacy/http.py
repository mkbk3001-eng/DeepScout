import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from backend.app.core.config import ROOT, settings

WEB = ROOT / "frontend/legacy"


def serve(port, action, workflow=None, advance=None):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, body, mime="application/json", status=200):
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if advance and self.path == "/desk.js":
                return self.reply((WEB / "desk.js").read_bytes(), "text/javascript")
            if advance and self.path in ("/", "/index.html"):
                return self.reply((WEB / "desk.html").read_bytes(), "text/html")
            if workflow and self.path != "/v1":
                if self.path == "/status":
                    return self.reply(
                        json.dumps(
                            dict(
                                ai=bool(
                                    os.environ.get(
                                        "DEEPSEEK_API_KEY",
                                        settings.deepseek_api_key.get_secret_value(),
                                    )
                                )
                            )
                        ).encode()
                    )
                return self.reply((WEB / "studio.html").read_bytes(), "text/html")
            self.reply((WEB / "index.html").read_bytes(), "text/html")

        def do_POST(self):
            if (
                self.headers.get("Host") != f"127.0.0.1:{port}"
                or self.headers.get("Origin") not in (None, f"http://127.0.0.1:{port}")
                or self.headers.get_content_type() != "application/json"
            ):
                return self.send_error(403)
            try:
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= 2000000:
                    raise ValueError("请求上限为 2 MB")
                data = json.loads(self.rfile.read(length))
                if self.path == "/jobs" and advance and data.get("op") in ("list", "open"):
                    return self.reply(json.dumps(advance(data)).encode())
                if self.path in ("/research", "/step") and workflow:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()

                    def emit(stage, message, **fields):
                        event = dict(stage=stage, message=message, **fields)
                        self.wfile.write(("data: " + json.dumps(event) + "\n\n").encode())
                        self.wfile.flush()

                    try:
                        result = (
                            advance(data, emit) if self.path == "/step" else workflow(data, emit)
                        )
                        emit("完成", "已完成", result=result)
                    except (BrokenPipeError, ConnectionResetError):
                        return
                    except ValueError as exc:
                        emit("错误", str(exc))
                    except Exception:
                        emit("错误", "工作流执行失败，请检查本地服务。")
                    return
                result = action(data)
                self.reply(json.dumps(result).encode())
            except ValueError as exc:
                self.reply(json.dumps(dict(error=str(exc))).encode(), status=400)
            except Exception:
                self.reply(json.dumps(dict(error="处理失败，请检查输入")).encode(), status=500)

    print(f"http://127.0.0.1:{port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
