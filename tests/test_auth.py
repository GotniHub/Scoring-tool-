import hashlib
import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import database


ROOT = Path(__file__).resolve().parents[1]


class LoginTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db_path = Path(temp.name) / "test.db"
        self.password = secrets.token_urlsafe(24)
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac("sha256", self.password.encode(), salt, 600_000)
        config = {
            "SCORECARD_USERNAME": "test-reviewer",
            "SCORECARD_PASSWORD_HASH": f"pbkdf2_sha256$600000${salt.hex()}${digest.hex()}",
        }
        for setting in (
            patch.dict(os.environ, config),
            patch.object(database, "database_url", return_value=""),
            patch.object(database, "database_path", return_value=self.db_path),
        ):
            setting.start()
            self.addCleanup(setting.stop)

    def open_page(self, path):
        app = AppTest.from_file(str(ROOT / path), default_timeout=15)
        # Ensure AppTest does not consult a developer's actual Cloud credentials.
        app.secrets["test_environment"] = True
        return app.run()

    def test_anonymous_pages_do_not_open_the_database(self):
        for path in ("home.py", "pages/Scorecard.py", "Scorecard.py"):
            with self.subTest(path=path):
                app = self.open_page(path)
                self.assertFalse(app.exception)
                self.assertEqual([w.label for w in app.text_input], ["Username", "Password"])
                self.assertFalse(self.db_path.exists())
                self.assertNotIn("portfolio_df", app.session_state)

    def test_missing_configuration_blocks_access(self):
        with patch.dict(os.environ, {"SCORECARD_USERNAME": "", "SCORECARD_PASSWORD_HASH": ""}):
            app = self.open_page("pages/Scorecard.py")
        self.assertFalse(app.exception)
        self.assertTrue(app.error)
        self.assertFalse(self.db_path.exists())
        self.assertNotIn("portfolio_df", app.session_state)

    def test_sign_in_and_sign_out(self):
        app = self.open_page("home.py")
        for password in ("wrong", self.password):
            fields = {w.label: w for w in app.text_input}
            fields["Username"].input("test-reviewer")
            fields["Password"].input(password)
            next(b for b in app.button if b.label == "Sign in").click().run()
            self.assertFalse(app.exception)
            if password == "wrong":
                self.assertTrue(app.error)
                self.assertFalse(self.db_path.exists())

        self.assertTrue(self.db_path.exists())
        self.assertIn("portfolio_df", app.session_state)
        self.assertIn("Brands in portfolio", [m.label for m in app.metric])
        next(b for b in app.sidebar.button if b.label == "Sign out").click().run()
        self.assertFalse(app.exception)
        self.assertNotIn("portfolio_df", app.session_state)
        self.assertIn("Sign in", [b.label for b in app.button])
        self.assertFalse(app.metric)
