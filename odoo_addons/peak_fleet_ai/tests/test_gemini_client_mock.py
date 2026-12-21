import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import requests

ADDON_ROOT = Path(__file__).resolve().parents[1]
if str(ADDON_ROOT) not in sys.path:
    sys.path.insert(0, str(ADDON_ROOT))

try:
    from odoo.addons.peak_fleet_ai.services import gemini_client
    from odoo.tests.common import TransactionCase, tagged

    BaseTestCase = TransactionCase
except ImportError:
    from services import gemini_client

    BaseTestCase = unittest.TestCase

    def tagged(*_args):
        return lambda cls: cls


@tagged("post_install", "-at_install")
class TestGeminiClientMock(BaseTestCase):
    def setUp(self):
        super().setUp()
        self._old_key = os.environ.get("AI_API_KEY")
        os.environ["AI_API_KEY"] = "test-secret-key-9876"

    def tearDown(self):
        if self._old_key is None:
            os.environ.pop("AI_API_KEY", None)
        else:
            os.environ["AI_API_KEY"] = self._old_key
        super().tearDown()

    @patch("requests.post")
    def test_01_chat_preserves_thought_signature(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "role": "model",
                        "parts": [
                            {
                                "functionCall": {
                                    "name": "get_route_price",
                                    "args": {"route_code": "HCM-VT", "seat_class": 16},
                                    "id": "call_1",
                                },
                                "thoughtSignature": "EqQBCqEB_sig_abc_123",
                            }
                        ],
                    }
                }
            ]
        }
        mock_post.return_value = mock_resp

        res = gemini_client.generate_chat_with_tools(
            contents=[{"role": "user", "parts": [{"text": "Bao gia HCM-VT"}]}]
        )
        self.assertTrue(res["ok"])
        self.assertFalse(res["fallback"])
        self.assertEqual(res["function_calls"][0]["name"], "get_route_price")
        self.assertEqual(res["model_parts"][0]["thoughtSignature"], "EqQBCqEB_sig_abc_123")

    @patch("requests.post")
    def test_02_vision_valid_json(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": '{"odometer_km": 125430, "confidence": "high"}'
                            }
                        ]
                    }
                }
            ]
        }
        mock_post.return_value = mock_resp

        res = gemini_client.extract_vision_json(
            b"fake-image", "image/jpeg", "Read odometer"
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["parsed"]["odometer_km"], 125430)

    @patch("requests.post")
    def test_03_vision_invalid_json_fallback(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "not-json{{"}]}}]
        }
        mock_post.return_value = mock_resp

        res = gemini_client.extract_vision_json(
            b"fake-image", "image/jpeg", "Read odometer"
        )
        self.assertFalse(res["ok"])
        self.assertTrue(res["fallback"])
        self.assertEqual(res["error_code"], "INVALID_JSON")

    @patch("requests.post")
    def test_04_timeout_and_401_fallback_masks_key(self, mock_post):
        mock_post.side_effect = requests.exceptions.Timeout("timed out")
        res_timeout = gemini_client.generate_chat_with_tools(
            contents=[{"role": "user", "parts": [{"text": "hi"}]}]
        )
        self.assertFalse(res_timeout["ok"])
        self.assertTrue(res_timeout["fallback"])
        self.assertEqual(res_timeout["error_code"], "TIMEOUT")

        mock_post.side_effect = None
        mock_resp = MagicMock()
        mock_resp.status_code = 401
        mock_post.return_value = mock_resp

        with self.assertLogs(gemini_client._logger, level="WARNING") as cm:
            res_auth = gemini_client.generate_chat_with_tools(
                contents=[{"role": "user", "parts": [{"text": "hi"}]}]
            )
        self.assertFalse(res_auth["ok"])
        self.assertEqual(res_auth["error_code"], "AUTH_ERROR")
        joined_logs = "\n".join(cm.output)
        self.assertNotIn("test-secret-key-9876", joined_logs)
        self.assertIn("***9876", joined_logs)

    @patch("time.sleep", return_value=None)
    @patch("requests.post")
    def test_05_rate_limit_429_fallback(self, mock_post, _mock_sleep):
        mock_resp = MagicMock()
        mock_resp.status_code = 429
        mock_post.return_value = mock_resp

        res = gemini_client.generate_chat_with_tools(
            contents=[{"role": "user", "parts": [{"text": "hi"}]}]
        )
        self.assertFalse(res["ok"])
        self.assertTrue(res["fallback"])
        self.assertEqual(res["error_code"], "RATE_LIMIT")


if __name__ == "__main__":
    unittest.main()
