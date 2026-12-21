"""Local demonstration server. Calls the validated verification engine; does not recalculate."""

from __future__ import annotations

import argparse
import errno
import json
import mimetypes
import sys
import traceback
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from rfi_demo.catalog import catalog_payload
from rfi_demo.errors import DemoInputError
from rfi_demo.paths import (
    default_output_root,
    default_scenarios_root,
    list_scenario_ids,
    resolve_scenario_dir,
    resolve_under,
    validate_download_name,
    validate_run_id,
)
from rfi_demo.present import present_run
from rfi_verify.controls import run_verification
from rfi_verify.reporting import write_outputs

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_BODY_BYTES = 16_384
SAFE_FETCH_SITES = {"same-origin", "none"}


class DemoApp:
    def __init__(self, scenarios_root: Path, output_root: Path) -> None:
        self.scenarios_root = scenarios_root.resolve()
        self.output_root = output_root.resolve()
        self.output_root.mkdir(parents=True, exist_ok=True)
        self.runs: dict[str, dict[str, Any]] = {}

    def list_scenarios(self) -> dict[str, Any]:
        ids = []
        for scenario_id in list_scenario_ids(self.scenarios_root):
            try:
                resolve_scenario_dir(scenario_id, self.scenarios_root)
            except DemoInputError:
                continue
            ids.append(scenario_id)
        return catalog_payload(ids)

    def verify(self, scenario_id: object) -> dict[str, Any]:
        scenario_dir = resolve_scenario_dir(scenario_id, self.scenarios_root)
        try:
            result = run_verification(scenario_dir)
        except Exception as exc:  # noqa: BLE001 - demonstration must fail closed
            raise DemoInputError(
                "Verification could not be completed for this scenario.",
                status=422,
                details=[str(exc)],
            ) from exc
        run_id = uuid.uuid4().hex
        run_dir = resolve_under(self.output_root, run_id)
        paths = write_outputs(result, run_dir)
        payload = present_run(
            run_id=run_id,
            scenario_id=scenario_dir.name,
            result=result,
            output_files=paths,
        )
        meta = {
            "run_id": run_id,
            "scenario_id": scenario_dir.name,
            "output_dir": str(run_dir),
        }
        (run_dir / "demo_run.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        self.runs[run_id] = {"meta": meta, "payload": payload, "output_dir": run_dir}
        return payload

    def get_run(self, run_id: object) -> dict[str, Any]:
        value = validate_run_id(run_id)
        stored = self.runs.get(value)
        if stored is None:
            run_dir = resolve_under(self.output_root, value)
            meta_path = run_dir / "demo_run.json"
            if not meta_path.is_file():
                raise DemoInputError("Unknown verification run.", status=404)
            raise DemoInputError(
                "This verification run is no longer loaded. Run the scenario again.",
                status=404,
            )
        return stored["payload"]

    def download(self, run_id: object, filename: object) -> tuple[Path, str]:
        value = validate_run_id(run_id)
        name = validate_download_name(filename)
        stored = self.runs.get(value)
        if stored is None:
            raise DemoInputError("Unknown verification run.", status=404)
        path = resolve_under(stored["output_dir"], name)
        if not path.is_file():
            raise DemoInputError("Report file is not available for this run.", status=404)
        content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
        if name.endswith(".jsonl"):
            content_type = "application/x-ndjson"
        elif name.endswith(".md"):
            content_type = "text/markdown; charset=utf-8"
        elif name.endswith(".csv"):
            content_type = "text/csv; charset=utf-8"
        return path, content_type


def make_handler(app: DemoApp) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "RFIDemo/0.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
            sys.stderr.write("%s - %s\n" % (self.address_string(), format % args))

        def do_GET(self) -> None:  # noqa: N802
            self._dispatch("GET")

        def do_POST(self) -> None:  # noqa: N802
            self._dispatch("POST")

        def do_HEAD(self) -> None:  # noqa: N802
            self._dispatch("HEAD")

        def do_PUT(self) -> None:  # noqa: N802
            self._method_not_allowed()

        def do_DELETE(self) -> None:  # noqa: N802
            self._method_not_allowed()

        def do_PATCH(self) -> None:  # noqa: N802
            self._method_not_allowed()

        def do_OPTIONS(self) -> None:  # noqa: N802
            self._method_not_allowed()

        def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
            self._send_json(
                code,
                {
                    "error": "This demonstration does not support that request.",
                    "synthetic_data": True,
                },
            )

        def _method_not_allowed(self) -> None:
            self._send_json(
                405,
                {
                    "error": "This demonstration does not support that request.",
                    "synthetic_data": True,
                },
            )

        def _dispatch(self, method: str) -> None:
            try:
                parsed = urlparse(self.path)
                path = unquote(parsed.path)
                self._enforce_local_host()
                if method in {"POST"}:
                    self._enforce_cross_site()
                if path == "/" and method in {"GET", "HEAD"}:
                    self._send_file(STATIC_DIR / "index.html", "text/html; charset=utf-8")
                    return
                if path == "/favicon.ico" and method in {"GET", "HEAD"}:
                    self._send_file(STATIC_DIR / "favicon.svg", "image/svg+xml")
                    return
                if path.startswith("/static/") and method in {"GET", "HEAD"}:
                    relative = path[len("/static/") :]
                    file_path = resolve_under(STATIC_DIR, relative)
                    if not file_path.is_file():
                        raise DemoInputError("Not found.", status=404)
                    content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
                    if file_path.suffix == ".js":
                        content_type = "text/javascript; charset=utf-8"
                    elif file_path.suffix == ".css":
                        content_type = "text/css; charset=utf-8"
                    self._send_file(file_path, content_type)
                    return
                if path == "/api/health" and method in {"GET", "HEAD"}:
                    self._send_json(200, {"ok": True, "synthetic_data": True})
                    return
                if path == "/api/scenarios" and method in {"GET", "HEAD"}:
                    self._send_json(200, app.list_scenarios())
                    return
                if path == "/api/verify" and method == "POST":
                    body = self._read_json()
                    if not isinstance(body, dict):
                        raise DemoInputError("Request body must be a JSON object.")
                    payload = app.verify(body.get("scenario_id"))
                    self._send_json(200, payload)
                    return
                if path.startswith("/api/runs/") and method in {"GET", "HEAD"}:
                    parts = [part for part in path.split("/") if part]
                    # api runs <run_id> [files <name>]
                    if len(parts) == 3:
                        self._send_json(200, app.get_run(parts[2]))
                        return
                    if len(parts) == 5 and parts[3] == "files":
                        file_path, content_type = app.download(parts[2], parts[4])
                        self._send_file(file_path, content_type, download_name=file_path.name)
                        return
                    raise DemoInputError("Not found.", status=404)
                raise DemoInputError("Not found.", status=404)
            except DemoInputError as exc:
                self._send_json(
                    exc.status,
                    {"error": exc.message, "details": exc.details, "synthetic_data": True},
                )
            except Exception:  # noqa: BLE001
                traceback.print_exc()
                self._send_json(
                    500,
                    {
                        "error": "The demonstration could not complete this request.",
                        "synthetic_data": True,
                    },
                )

        def _enforce_local_host(self) -> None:
            host = self.headers.get("Host", "")
            port = int(self.server.server_address[1])
            if not _host_allowed(host, port):
                raise DemoInputError("Request host is not the local demonstration address.", status=403)

        def _enforce_cross_site(self) -> None:
            site = self.headers.get("Sec-Fetch-Site")
            if site is not None and site not in SAFE_FETCH_SITES:
                raise DemoInputError("Cross-site requests are refused.", status=403)
            origin = self.headers.get("Origin")
            if origin is not None:
                host = self.headers.get("Host", "")
                if not _origin_allowed(origin, host):
                    raise DemoInputError("Cross-site requests are refused.", status=403)

        def _read_json(self) -> Any:
            content_type = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            length_header = self.headers.get("Content-Length", "0")
            try:
                length = int(length_header)
            except ValueError as exc:
                raise DemoInputError("Invalid request length.") from exc
            if length < 0 or length > MAX_BODY_BYTES:
                raise DemoInputError("Request body is too large.")
            raw = self.rfile.read(length) if length else b""
            if not raw:
                raise DemoInputError("Request body is required.")
            if content_type != "application/json":
                raise DemoInputError("Verification requests must use JSON.", status=415)
            try:
                return json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise DemoInputError("Request body must be valid JSON.") from exc

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            data = json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def _send_file(self, path: Path, content_type: str, download_name: str | None = None) -> None:
            data = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if download_name:
                self.send_header("Content-Disposition", f'attachment; filename="{download_name}"')
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

    return Handler


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Launch the Rocket Financial Integrity interactive demonstration."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Port (default 8765)")
    parser.add_argument(
        "--scenarios-root",
        default=str(default_scenarios_root()),
        help="Directory of synthetic scenario folders",
    )
    parser.add_argument(
        "--output-root",
        default=str(default_output_root()),
        help="Directory for demonstration run artifacts",
    )
    return parser


def _host_allowed(host: str, port: int) -> bool:
    value = host.strip().lower()
    allowed = {
        f"127.0.0.1:{port}",
        f"localhost:{port}",
        f"[::1]:{port}",
    }
    if port == 80:
        allowed.update({"127.0.0.1", "localhost", "[::1]"})
    return value in allowed


def _origin_allowed(origin: str, host: str) -> bool:
    parsed = urlparse(origin)
    if parsed.scheme != "http" or not parsed.netloc:
        return False
    return parsed.netloc.lower() == host.strip().lower()


def serve(host: str, port: int, scenarios_root: Path, output_root: Path) -> ThreadingHTTPServer:
    app = DemoApp(scenarios_root, output_root)
    try:
        server = ThreadingHTTPServer((host, port), make_handler(app))
    except OSError as exc:
        if exc.errno == errno.EADDRINUSE:
            raise OSError(
                errno.EADDRINUSE,
                f"Port {port} is already in use. Stop the other demonstration, or start this one with --port and a free port.",
            ) from exc
        raise
    server.demo_app = app  # type: ignore[attr-defined]
    return server


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    host = args.host
    if host not in {"127.0.0.1", "localhost", "::1"}:
        print("The demonstration binds to a local address only.", file=sys.stderr)
        return 2
    scenarios_root = Path(args.scenarios_root)
    output_root = Path(args.output_root)
    if not scenarios_root.is_dir():
        print(f"scenario directory not found: {scenarios_root}", file=sys.stderr)
        return 2
    try:
        server = serve(host, args.port, scenarios_root, output_root)
    except OSError as exc:
        if exc.errno == errno.EADDRINUSE:
            print(str(exc.strerror or exc), file=sys.stderr)
            return 2
        raise
    bound_host, bound_port = server.server_address[:2]
    print(
        f"Rocket Financial Integrity demonstration\n"
        f"Synthetic data only. Eligibility is not approval. Nothing is paid.\n"
        f"Open http://{bound_host}:{bound_port}/\n"
        f"Press Ctrl+C to stop.",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0
