import json
import sqlite3
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest

import ai_provider
import dnd_fork
import memoria_narrativa as memory


def test_config_restart(tmp_path, monkeypatch):
    game = SimpleNamespace(KEY_FILE=str(tmp_path / ".gemini_api_key"), MODELLO="gemini")
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    monkeypatch.setenv("GEMINI_API_KEY", "solo-google")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    store = ai_provider.ProviderStore(conn, game)
    with pytest.raises(ValueError):
        store.save({"provider": "openai"})
    assert store.current().secret == "solo-google"
    store.save({"provider": "openai", "api_key": "solo-openai", "model": "gpt-4.1"})
    restarted = ai_provider.ProviderStore(conn, game)
    assert restarted.current() == ai_provider.Config("openai", "gpt-4.1", "solo-openai")
    assert "solo-openai" not in conn.execute("select settings from web_ai").fetchone()[0]
    restarted.save({"provider": "openai", "remove": True})
    assert not restarted.current()
    assert restarted.save({"provider": "gemini"})["configured"]
    conn.close()


@pytest.mark.parametrize("name", ["anthropic", "openai", "mistral"])
def test_adapter(name):
    config = ai_provider.Config(name, "modello", "test-key")
    history = [{"role": role, "parts": [{"text": role}]} for role in ["user", "model", "user"]]
    result = ({"content": [{"text": "ok", "type": "text"}], "stop_reason": "end_turn"}
              if name == "anthropic" else {"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}]})
    with patch.object(httpx, "post") as post:
        post.return_value.json.return_value = result
        assert dnd_fork.chiama_gemini(history, config, "regole", temperature=0.2) == "ok"
        payload = post.call_args.kwargs["json"]
        assert payload["messages"][-2]["role"] == "assistant"
        assert payload["temperature"] == 0.2 and "regole" in json.dumps(payload)
        assert post.call_args.args[0] == ai_provider.ENDPOINTS[name]
        assert "test-key" not in str(payload)
        with pytest.raises(ValueError):
            dnd_fork.chiama_gemini(history, config, "regole", pdf_path="scansione.pdf")
        assert post.call_count == 1
        post.return_value.json.return_value = {}
        with pytest.raises(ValueError):
            dnd_fork.chiama_gemini(history, config, "regole")


@pytest.mark.parametrize("provider", ["gemini", "openai", "anthropic", "mistral"])
def test_ripresa_timeout_narratore(provider):
    from ASIA.narratore import Narratore
    from unittest.mock import Mock

    adv = {"storia": [{"role": "user", "parts": [{"text": "Avanzo."}]}],
           "stato_dungeon": {"ironsworn": {"narrazione_in_sospeso": {"riga": 1}}}}
    config = ai_provider.Config(provider, "modello", "test-key")
    if provider == "gemini":
        error = httpx.ReadTimeout("timeout")
    else:
        with patch.object(httpx, "post", side_effect=httpx.ReadTimeout("timeout")):
            with pytest.raises(ai_provider.ProviderTimeout) as failure:
                dnd_fork.chiama_gemini(adv["storia"], config, "regole")
            error = failure.value
    generate = Mock(side_effect=[error, "Il sentiero è libero."])
    assert Narratore().narra(generate, adv, config, "regole", None, domanda=False) == ("Il sentiero è libero.", False)
    assert generate.call_count == 2


def test_memory_delta():
    adv = {}
    memory.extract(adv, 'Voce.\n[MEMORIA] {"eventi":{"A":"morto"},"sospetti":{"B":"furto"}}')
    memory.extract(adv, 'Esito.\n[MEMORIA] {"eventi":{"A":null},"sospetti":{"B":null},"indizi":{"C":"sigillo"}}')
    assert "morto" in memory.describe(adv) and "furto" not in memory.describe(adv)
    assert memory.extract(adv, 'Scena\n[MEMORIA] {errore') == "Scena"
    assert "sigillo" in memory.context(adv)
