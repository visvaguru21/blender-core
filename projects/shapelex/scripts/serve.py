#!/usr/bin/env python3
"""Serve the built static app with local deep-link fallback, bound to loopback."""

from __future__ import annotations

import argparse
import json
import gzip
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import unquote, urlsplit
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from review_identity import review_fingerprint
REVIEW_LOCK = threading.Lock()


def load_review_sources(fallback: list[dict]) -> dict:
    source_path = ROOT / "content/entries.yaml"
    sources = yaml.safe_load(source_path.read_text()) if source_path.is_file() else fallback
    return {item["id"]: item for item in sources}


def current_review_revision(entry: dict, sources: dict | None = None) -> str:
    source = (sources if sources is not None else load_review_sources([entry])).get(entry["id"])
    if not source:
        raise ValueError("Entry source changed; rebuild the catalogue before reviewing")
    revision = review_fingerprint(source, (ROOT / "public/plates" / f"{entry['id']}.svg").read_bytes())
    if entry.get("reviewFingerprint") != revision:
        raise ValueError("Entry or plate changed; rebuild the catalogue before reviewing")
    return revision


def should_serve_app_shell(request_path: str, local_path: str) -> bool:
    path = Path(request_path)
    return not Path(local_path).exists() and not path.suffix and not request_path.startswith(("/data/", "/plates/", "/geometry/", "/api/"))


def accepts_gzip(header: str) -> bool:
    for item in header.split(","):
        coding, *parameters = item.strip().casefold().split(";")
        if coding != "gzip":
            continue
        quality = next((value.split("=", 1)[1].strip() for value in parameters if value.strip().startswith("q=")), "1")
        try:
            return float(quality) > 0
        except ValueError:
            return False
    return False


class ShapeLexHandler(SimpleHTTPRequestHandler):
    def send_head(self):
        parsed = urlsplit(self.path)
        source = Path(self.translate_path(parsed.path))
        compressed = Path(str(source) + ".gz")
        if (
            source.suffix == ".json"
            and source.is_file()
            and compressed.is_file()
            and accepts_gzip(self.headers.get("Accept-Encoding", ""))
        ):
            stream = compressed.open("rb")
            stat = compressed.stat()
            self.send_response(200)
            self.send_header("Content-Type", self.guess_type(str(source)))
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
            self.send_header("Content-Length", str(stat.st_size))
            self.send_header("Last-Modified", self.date_time_string(stat.st_mtime))
            self.end_headers()
            return stream
        return super().send_head()

    def do_GET(self) -> None:
        parsed = urlsplit(self.path)
        if parsed.path == "/api/review":
            catalogue = json.loads((ROOT / "public/data/catalogue.json").read_text(encoding="utf-8"))
            state_path = ROOT / "content/review-state.json"
            reviews = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
            entries = []
            sources = load_review_sources(catalogue["entries"])
            for entry in catalogue["entries"]:
                if entry.get("contentStatus") != "draft-imported":
                    continue
                try:
                    revision = current_review_revision(entry, sources)
                except (ValueError, OSError) as error:
                    return self.send_json(409, {"error": str(error)})
                review = reviews.get(entry["id"], {})
                if review.get("fingerprint") != revision and review:
                    reviews[entry["id"]] = {**review, "status": "needs-review", "previousStatus": review.get("status")}
                if reviews.get(entry["id"], {}).get("status") != "approved":
                    entries.append(entry)
            return self.send_json(200, {"entries": entries, "reviews": reviews})
        path = self.translate_path(parsed.path)
        if should_serve_app_shell(parsed.path, path):
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self) -> None:
        parsed = urlsplit(self.path)
        prefix = "/api/review/"
        if not parsed.path.startswith(prefix):
            return self.send_json(404, {"error": "Unknown endpoint"})
        host = urlsplit("//" + self.headers.get("Host", "")).hostname
        origin = self.headers.get("Origin")
        origin_host = urlsplit(origin).hostname if origin else None
        if host not in {"127.0.0.1", "localhost", "::1"} or (origin and origin_host not in {"127.0.0.1", "localhost", "::1"}):
            return self.send_json(403, {"error": "Review API accepts local browser requests only"})
        if self.headers.get("Sec-Fetch-Site") not in {None, "same-origin", "none"}:
            return self.send_json(403, {"error": "Cross-site review requests are not allowed"})
        entry_id = unquote(parsed.path[len(prefix):])
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.send_json(400, {"error": "Invalid Content-Length"})
        if length < 0:
            return self.send_json(400, {"error": "Invalid Content-Length"})
        if length > 4096:
            return self.send_json(413, {"error": "Request too large"})
        try:
            payload = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return self.send_json(400, {"error": "Expected a JSON review decision"})
        if not isinstance(payload, dict) or payload.get("status") not in {"approved", "rejected"}:
            return self.send_json(400, {"error": "Status must be approved or rejected"})
        if not isinstance(payload.get("note", ""), str) or len(payload.get("note", "")) > 500:
            return self.send_json(400, {"error": "Review note must be 500 characters or fewer"})
        catalogue_path = ROOT / "public/data/catalogue.json"
        entries = json.loads(catalogue_path.read_text(encoding="utf-8"))["entries"]
        entry = next((item for item in entries if item["id"] == entry_id), None)
        if not entry or entry.get("contentStatus") != "draft-imported":
            return self.send_json(404, {"error": "Draft entry not found"})
        try:
            revision = current_review_revision(entry)
        except (ValueError, OSError) as error:
            return self.send_json(409, {"error": str(error)})
        if payload.get("fingerprint") != revision:
            return self.send_json(409, {"error": "This entry or plate changed. Reload the review queue before saving a decision."})
        state_path = ROOT / "content/review-state.json"
        with REVIEW_LOCK:
            reviews = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
            reviews[entry_id] = {
                "status": payload["status"],
                "reviewedBy": "local",
                "reviewedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "note": payload.get("note", "").strip(),
                "fingerprint": revision,
            }
            temporary = state_path.with_suffix(".json.tmp")
            temporary.write_text(json.dumps(reviews, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            temporary.replace(state_path)
            saved = reviews[entry_id]
        self.send_json(200, {"id": entry_id, **saved})

    def send_json(self, status: int, data: dict) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


class ShapeLexServer(ThreadingHTTPServer):
    # Browsers open bursts of card/thumbnail connections while other local
    # work may briefly delay accept(). The stdlib default backlog is only 5.
    request_queue_size = 128


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=4173)
    parser.add_argument("--directory", type=Path, default=Path(__file__).resolve().parents[1] / "public")
    args = parser.parse_args()
    directory = args.directory.resolve()
    if not (directory / "index.html").is_file():
        parser.error(f"build the catalogue first; missing {directory / 'index.html'}")
    handler = partial(ShapeLexHandler, directory=str(directory))
    server = ShapeLexServer(("127.0.0.1", args.port), handler)
    print(f"ShapeLex available at http://127.0.0.1:{args.port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
