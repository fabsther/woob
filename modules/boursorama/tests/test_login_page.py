import logging
from unittest import TestCase

from ..pages import PasswordPage


class MockBrowser:
    logger = logging.getLogger(__name__)


def make_page(html):
    content = html.encode("utf-8")
    response = type(
        "MockResponse",
        (),
        {
            "url": "https://clients.boursobank.com/connexion/saisie-mot-de-passe",
            "headers": {"content-type": "text/html; charset=utf-8"},
            "text": html,
            "content": content,
            "encoding": "utf-8",
        },
    )()
    return PasswordPage(MockBrowser(), response)


class TestPasswordPage(TestCase):
    def test_mitigation_interstitial_is_not_the_login_page(self):
        page = make_page(
            """<!doctype html>
            <html>
              <head>
                <title>Connexion BoursoBank</title>
                <script>
                  document.cookie="__brs_mit=abc123; domain=." +
                    window.location.hostname + "; path=/; ";
                  window.location.reload();
                </script>
              </head>
              <body></body>
            </html>"""
        )

        self.assertFalse(page.is_html_loaded())
        self.assertEqual(page.get_document_cookie(), ("__brs_mit", "abc123"))

    def test_real_login_form_is_loaded(self):
        page = make_page(
            """<!doctype html>
            <html>
              <head><title>Connexion BoursoBank</title></head>
              <body>
                <form name="form">
                  <input name="form[clientNumber]">
                </form>
              </body>
            </html>"""
        )

        self.assertTrue(page.is_html_loaded())
        self.assertEqual(page.get_document_cookie(), (None, None))
