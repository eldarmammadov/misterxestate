import logging
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from xml.etree import ElementTree as ET

import requests
from sqlalchemy import select

from app import PUBLIC_PAGES, SITEMAP_NAMESPACE, callbacks, canonical_origin, create_app


class EstateBackendTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app = create_app({
            "TESTING": True,
            "PRODUCTION": False,
            "DATABASE_URL": "sqlite:///" + str(Path(self.tmp.name) / "test.sqlite"),
            "PUBLIC_BASE_URL": "https://estate.example/",
            "TELEGRAM_BOT_TOKEN": "12345:mock_only_do_not_use",
            "TELEGRAM_CHAT_ID": "-1001234567",
        })
        self.addCleanup(self.app.extensions["callback_engine"].dispose)
        migration = self.app.test_cli_runner().invoke(args=["init-db"])
        self.assertEqual(migration.exit_code, 0, migration.output)
        self.client = self.app.test_client()

    def db_rows(self):
        with self.app.extensions["callback_engine"].connect() as conn:
            return conn.execute(select(callbacks)).mappings().all()

    def test_public_routes_and_canonical_sitemap(self):
        response = self.client.get("/sitemap.xml", base_url="https://untrusted.example")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "application/xml")
        xml = ET.fromstring(response.data)
        ns = {"s": SITEMAP_NAMESPACE}
        paths = ["/", *("/" + p for p in PUBLIC_PAGES)]
        self.assertEqual(list(dict.fromkeys(paths)), paths)
        self.assertEqual([e.text for e in xml.findall("s:url/s:loc", ns)],
                         ["https://estate.example" + path for path in paths])
        for path in paths:
            with self.subTest(path=path):
                with self.client.get(path) as page:
                    self.assertEqual(page.status_code, 200)
                    self.assertIn("<https://estate.example" + path + '>; rel="canonical"',
                                  page.headers.getlist("Link"))
        self.assertEqual(self.client.get("/index.html").location, "/")
        self.assertEqual(self.client.get("/services/unknown.html").status_code, 404)
        self.assertNotIn("canonical", self.client.get("/services/unknown.html").headers.get("Link", ""))
        self.assertEqual(self.client.get("/app.py").status_code, 404)

    def test_robots_blocks_private_routes(self):
        robots = self.client.get("/robots.txt").get_data(as_text=True)
        self.assertIn("Sitemap: https://estate.example/sitemap.xml", robots)
        self.assertIn("Disallow: /callback-requests", robots)
        self.assertIn("Disallow: /api/", robots)
        self.assertIn("noindex", self.client.get("/callback-requests").headers["X-Robots-Tag"])
        self.assertIn("noindex", self.client.get("/healthz").headers["X-Robots-Tag"])

    def test_valid_request_commits_before_alert_and_deduplicates(self):
        telegram = Mock(status_code=200)
        telegram.json.return_value = {"ok": True}

        def confirmed_send(url, **kwargs):
            self.assertTrue(url.endswith("/sendMessage"))
            self.assertEqual(kwargs["timeout"], (2.5, 4))
            self.assertFalse(kwargs["allow_redirects"])
            self.assertEqual(kwargs["json"]["chat_id"], "-1001234567")
            self.assertIn("Villa konsyerji", kwargs["json"]["text"])
            self.assertIn("+994507123456", kwargs["json"]["text"])
            self.assertEqual(self.db_rows()[0]["phone"], "+994507123456")
            return telegram

        with patch("app.requests.post", side_effect=confirmed_send) as sender:
            for phone in ("050 712 34 56", "+994 50 712 34 56"):
                result = self.client.post("/api/callback-requests",
                                          json={"phone": phone, "service": "villa"})
                self.assertEqual(result.status_code, 201)
                self.assertEqual(result.json, {"saved": True})
            sender.assert_called_once()
        self.assertEqual(len(self.db_rows()), 1)

    def test_invalid_and_cross_site_requests_do_not_alert(self):
        with patch("app.requests.post") as sender:
            for data in [{"phone": "unknown!", "service": "villa"},
                         {"phone": "0507123456", "service": "unrecognized"},
                         {"phone": "0507123456", "service": []}]:
                result = self.client.post("/api/callback-requests", json=data)
                self.assertEqual(result.status_code, 422)
            response = self.client.post("/api/callback-requests",
                                        json={"phone": "0507123456", "service": "villa"},
                                        headers={"Origin": "https://other.example"})
            self.assertEqual(response.status_code, 403)
            sender.assert_not_called()
        self.assertEqual(self.db_rows(), [])

    def test_failed_alert_preserves_saved_request_without_leaking_credentials(self):
        secret = self.app.config["TELEGRAM_BOT_TOKEN"]
        with self.assertLogs(self.app.logger, level=logging.WARNING) as captured:
            with patch("app.requests.post", side_effect=requests.Timeout(secret)):
                response = self.client.post("/api/callback-requests",
                                            json={"phone": "0507123456", "service": "watch"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(self.db_rows()), 1)
        self.assertNotIn(secret, "\n".join(captured.output))
        self.assertNotIn("0507123456", "\n".join(captured.output))

    def test_missing_optional_telegram_configuration_is_not_an_error(self):
        self.app.config["TELEGRAM_BOT_TOKEN"] = ""
        with patch("app.requests.post") as sender:
            response = self.client.post("/api/callback-requests",
                                        json={"phone": "0507123456", "service": "watch"})
            sender.assert_not_called()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(self.db_rows()), 1)

    def test_rejects_malformed_public_origins(self):
        for origin in ("https://user:password@estate.example", "https://estate.example/path",
                       "https://estate.example:65536", "https://estate.example?debug",
                       "https://estate.example\nrobots", "javascript:alert(1)"):
            with self.subTest(origin=origin), self.assertRaises(RuntimeError):
                canonical_origin(origin)


if __name__ == "__main__":
    unittest.main()
