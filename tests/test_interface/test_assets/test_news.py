import pytest
import streamlit as st
import requests

from forexalt.interface.assets.news import get_news


# Helper to simulate a requests
class MockResponse:
    def __init__(self, status_code=200, json_data=None, text=""):
        self.status_code = status_code
        self._json = json_data
        self.text = text

    def json(self):
        if self._json is None:
            raise ValueError("Invalid JSON")
        return self._json


def test_get_news_missing_api_key(monkeypatch):
    monkeypatch.setattr(st, "secrets", {}) 

    with pytest.raises(RuntimeError) as exc:
        get_news("euro")

    assert "Missing NEWSAPI_KEY" in str(exc.value)


def test_get_news_success(monkeypatch):
    fake_articles = [
        {"title": "News 1"},
        {"title": "News 2"},
    ]

    monkeypatch.setattr(st, "secrets", {"NEWSAPI_KEY": "fake-key"})

    def fake_get(url, params=None, timeout=6):
        return MockResponse(
            status_code=200,
            json_data={"status": "ok", "articles": fake_articles},
            text="OK"
        )

    monkeypatch.setattr(requests, "get", fake_get)

    articles = get_news("euro", page_size=5)

    assert len(articles) == 2
    assert articles[0]["title"] == "News 1"


def test_get_news_network_error(monkeypatch):
    monkeypatch.setattr(st, "secrets", {"NEWSAPI_KEY": "abc"})

    def fake_get(*args, **kwargs):
        raise requests.RequestException("Connection failed")

    monkeypatch.setattr(requests, "get", fake_get)

    with pytest.raises(RuntimeError) as exc:
        get_news("euro")

    assert "Network error" in str(exc.value)



def test_get_news_http_error(monkeypatch):
    monkeypatch.setattr(st, "secrets", {"NEWSAPI_KEY": "abc"})

    def fake_get(*args, **kwargs):
        return MockResponse(status_code=500, text="Server error")

    monkeypatch.setattr(requests, "get", fake_get)

    with pytest.raises(RuntimeError) as exc:
        get_news("inflation")

    assert "HTTP error 500" in str(exc.value)



def test_get_news_invalid_json(monkeypatch):
    monkeypatch.setattr(st, "secrets", {"NEWSAPI_KEY": "abc"})

    
    def fake_get(*args, **kwargs):
        return MockResponse(status_code=200, json_data=None)

    monkeypatch.setattr(requests, "get", fake_get)

    with pytest.raises(RuntimeError) as exc:
        get_news("usd")

    assert "Invalid JSON" in str(exc.value)


def test_get_news_api_error_status(monkeypatch):
    monkeypatch.setattr(st, "secrets", {"NEWSAPI_KEY": "abc"})

    def fake_get(*args, **kwargs):
        return MockResponse(
            status_code=200,
            json_data={
                "status": "error",
                "code": "invalidQuery",
                "message": "Query parameter missing"
            }
        )

    monkeypatch.setattr(requests, "get", fake_get)

    with pytest.raises(RuntimeError) as exc:
        get_news("")

    msg = str(exc.value)
    assert "NewsAPI error" in msg
    assert "invalidQuery" in msg
    assert "Query parameter missing" in msg
