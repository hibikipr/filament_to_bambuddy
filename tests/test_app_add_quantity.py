"""Adding several spools at once: the 1-50 clamp and a failure partway through
(the web app's counterpart of NozzleCast's Quantity stepper)."""

from unittest.mock import MagicMock, patch

import pytest

import app
import i18n

FIELDS = {"material": "PLA", "brand": "eSUN", "color_name": "Black", "rgba": "000000FF"}


def _resp(status, body=None, text=""):
    r = MagicMock()
    r.status_code = status
    r.json.return_value = body if body is not None else {}
    r.text = text
    return r


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "CACHE_FILE", tmp_path / "cache.json")
    monkeypatch.setattr(app, "BAMBUDDY_API_KEY", "k")
    app.app.config["TESTING"] = True
    return app.app.test_client()


def _add(client, quantity, side_effect):
    with patch.object(app, "_inventory_backend", return_value=app.INVENTORY_BUILTIN), \
            patch("requests.post", side_effect=side_effect) as post:
        r = client.post("/api/spool", json={"barcode": "", "quantity": quantity, "fields": dict(FIELDS)})
    return r, post


def test_quantity_creates_that_many_spools(client):
    r, post = _add(client, 3, lambda *a, **k: _resp(201))
    d = r.get_json()
    assert post.call_count == 3
    assert (d["ok"], d["created"], d["requested"]) == (True, 3, 3)


@pytest.mark.parametrize("asked,expected", [(0, 1), (-4, 1), (999, 50)])
def test_quantity_is_clamped_to_1_50(client, asked, expected):
    r, post = _add(client, asked, lambda *a, **k: _resp(201))
    assert post.call_count == expected
    assert r.get_json()["requested"] == expected


def test_failure_partway_stops_and_reports_how_many_went_in(client):
    answers = iter([_resp(201), _resp(201), _resp(500, text="boom")])
    r, post = _add(client, 5, lambda *a, **k: next(answers))
    d = r.get_json()
    assert post.call_count == 3  # stops at the first failure
    assert (d["ok"], d["created"], d["requested"]) == (False, 2, 5)
    assert d["errors"] and d["errors"][0].startswith("500")
    assert r.status_code == 200  # some spools went in, so the page reads created/requested


def test_every_language_has_the_partial_message():
    for lang in i18n.SUPPORTED if hasattr(i18n, "SUPPORTED") else ("en", "de", "es", "fr", "ja", "it", "ko", "pt", "zh", "zh-TW", "tr"):
        text = i18n.get_translation(lang, "submit.partial", count=2, requested=5, error="E")
        assert "submit.partial" not in text and "{" not in text, lang
