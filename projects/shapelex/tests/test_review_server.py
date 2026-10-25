import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
import yaml


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "serve.py"
SPEC = importlib.util.spec_from_file_location("shapelex_serve", SCRIPT)
serve = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(serve)


class CapturingHandler(serve.ShapeLexHandler):
    def send_json(self, status, data):
        self.result = (status, data)


def make_handler(root, path="/api/review", payload=None, headers=None):
    handler = object.__new__(CapturingHandler)
    handler.path = path
    handler.headers = headers or {"Host": "127.0.0.1:4173"}
    if payload and payload.get("status") in {"approved", "rejected"} and "fingerprint" not in payload:
        entry_id = path.rsplit("/", 1)[-1]
        entries = json.loads((root / "public/data/catalogue.json").read_text())["entries"]
        entry = next((item for item in entries if item["id"] == entry_id), None)
        if entry:
            payload = {**payload, "fingerprint": entry.get("reviewFingerprint")}
    body = json.dumps(payload or {}).encode()
    handler.headers.setdefault("Content-Length", str(len(body)))
    handler.rfile = io.BytesIO(body)
    handler.root = root
    return handler


class ReviewServerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        (self.root / "public/data").mkdir(parents=True)
        (self.root / "content").mkdir()
        (self.root / "public/plates").mkdir()
        entries = [
            {"id": "draft-term", "name": "Draft term", "contentStatus": "draft-imported"},
            {"id": "published-term", "name": "Published term", "contentStatus": "published"},
        ]
        plate = b'<svg><text>Draft term</text></svg>'
        (self.root / "public/plates/draft-term.svg").write_bytes(plate)
        entries[0]["reviewFingerprint"] = serve.review_fingerprint(entries[0], plate)
        (self.root / "public/data/catalogue.json").write_text(json.dumps({"entries": entries}))
        self.original_root = serve.ROOT
        serve.ROOT = self.root

    def tearDown(self):
        serve.ROOT = self.original_root
        self.temporary.cleanup()

    def test_deep_links_fall_back_but_missing_assets_do_not(self):
        self.assertTrue(serve.should_serve_app_shell("/i/draft-term", "/public/i/draft-term"))
        self.assertTrue(serve.should_serve_app_shell("/c/edge", "/public/c/edge"))
        self.assertFalse(serve.should_serve_app_shell("/styles.css", "/public/styles.css"))
        self.assertFalse(serve.should_serve_app_shell("/plates/missing.svg", "/public/plates/missing.svg"))

    def test_gzip_negotiation_respects_quality_values(self):
        self.assertTrue(serve.accepts_gzip("gzip, br"))
        self.assertTrue(serve.accepts_gzip("br;q=1, gzip;q=0.5"))
        self.assertFalse(serve.accepts_gzip("gzip;q=0, br"))
        self.assertFalse(serve.accepts_gzip("br, deflate"))

    def test_review_queue_and_decision_persist_locally(self):
        handler = make_handler(self.root)
        handler.do_GET()
        self.assertEqual(handler.result[0], 200)
        self.assertEqual([item["id"] for item in handler.result[1]["entries"]], ["draft-term"])
        handler = make_handler(self.root, "/api/review/draft-term", {"status": "approved", "note": "Reviewed locally"})
        handler.do_POST()
        self.assertEqual(handler.result[0], 200)
        self.assertEqual(handler.result[1]["reviewedBy"], "local")
        self.assertEqual(handler.result[1]["note"], "Reviewed locally")
        self.assertIn("T", handler.result[1]["reviewedAt"])
        state = json.loads((self.root / "content/review-state.json").read_text())
        self.assertEqual(state["draft-term"]["status"], "approved")
        handler = make_handler(self.root)
        handler.do_GET()
        self.assertEqual(handler.result[1]["entries"], [])

    def test_decision_from_an_old_browser_revision_is_rejected(self):
        handler = make_handler(self.root, "/api/review/draft-term", {"status": "approved", "fingerprint": "stale"})
        handler.do_POST()
        self.assertEqual(handler.result[0], 409)
        self.assertFalse((self.root / "content/review-state.json").exists())

    def test_edited_plate_requires_rebuild_and_returns_approved_entry_to_queue(self):
        handler = make_handler(self.root, "/api/review/draft-term", {"status": "approved"})
        handler.do_POST()
        self.assertEqual(handler.result[0], 200)
        plate = b'<svg><text>New illustration</text></svg>'
        (self.root / "public/plates/draft-term.svg").write_bytes(plate)
        handler = make_handler(self.root)
        handler.do_GET()
        self.assertEqual(handler.result[0], 409)
        catalogue = json.loads((self.root / "public/data/catalogue.json").read_text())
        entry = catalogue["entries"][0]
        entry["reviewFingerprint"] = serve.review_fingerprint(entry, plate)
        (self.root / "public/data/catalogue.json").write_text(json.dumps(catalogue))
        handler = make_handler(self.root)
        handler.do_GET()
        self.assertEqual(handler.result[0], 200)
        self.assertEqual([item["id"] for item in handler.result[1]["entries"]], ["draft-term"])
        self.assertEqual(handler.result[1]["reviews"]["draft-term"]["status"], "needs-review")

    def test_changed_source_cannot_be_reviewed_using_an_old_catalogue(self):
        catalogue = json.loads((self.root / "public/data/catalogue.json").read_text())
        catalogue["entries"][0]["name"] = "Changed source name"
        (self.root / "content/entries.yaml").write_text(yaml.safe_dump(catalogue["entries"]))
        handler = make_handler(self.root, "/api/review/draft-term", {"status": "approved"})
        handler.do_POST()
        self.assertEqual(handler.result[0], 409)

    def test_concurrent_decisions_keep_both_reviews(self):
        catalogue = json.loads((self.root / "public/data/catalogue.json").read_text())
        extra = {"id": "another-draft", "name": "Another draft", "contentStatus": "draft-imported"}
        plate = b'<svg><text>Another draft</text></svg>'
        (self.root / "public/plates/another-draft.svg").write_bytes(plate)
        extra["reviewFingerprint"] = serve.review_fingerprint(extra, plate)
        catalogue["entries"].append(extra)
        (self.root / "public/data/catalogue.json").write_text(json.dumps(catalogue))
        def approve(entry_id):
            handler = make_handler(self.root, "/api/review/" + entry_id, {"status": "approved"})
            handler.do_POST()
            return handler.result[0]
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(list(pool.map(approve, ("draft-term", "another-draft"))), [200, 200])
        self.assertEqual(set(json.loads((self.root / "content/review-state.json").read_text())), {"draft-term", "another-draft"})

    def test_invalid_content_length_is_a_readable_error(self):
        for value in ("-1", "not-a-number"):
            handler = make_handler(self.root, "/api/review/draft-term", {"status": "approved"}, {"Host": "127.0.0.1", "Content-Length": value})
            handler.do_POST()
            self.assertEqual(handler.result[0], 400)

    def test_review_endpoint_rejects_unknown_ids_bad_status_and_cross_site_calls(self):
        cases = [
            ("/api/review/unknown", {"status": "approved"}, {"Host": "127.0.0.1"}, 404),
            ("/api/review/draft-term", {"status": "maybe"}, {"Host": "127.0.0.1"}, 400),
            ("/api/review/draft-term", {"status": "approved"}, {"Host": "127.0.0.1", "Origin": "https://example.org"}, 403),
        ]
        for path, payload, headers, expected in cases:
            handler = make_handler(self.root, path, payload, headers)
            handler.do_POST()
            self.assertEqual(handler.result[0], expected)


if __name__ == "__main__":
    unittest.main()
