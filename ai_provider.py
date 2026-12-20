"""Configurazione IA web e adattatori per i servizi di narrazione."""
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import tempfile
import threading

import httpx

ENDPOINTS = {
    "openai": "https://api.openai.com/v1/chat/completions",
    "anthropic": "https://api.anthropic.com/v1/messages",
    "mistral": "https://api.mistral.ai/v1/chat/completions",
}


class ProviderTimeout(ValueError):
    """Il servizio non ha risposto entro il limite di tempo."""


@dataclass(frozen=True)
class Config:
    provider: str
    model: str
    secret: str = field(repr=False)

    def __bool__(self):
        return bool(self.secret)


class ProviderStore:
    """Solo provider e modelli nel DB. Le credenziali rimangono sul server."""
    def __init__(self, conn, game):
        self.conn = conn
        self.game = game
        self.lock = threading.RLock()
        with conn:
            conn.execute("CREATE TABLE IF NOT EXISTS web_ai (id INTEGER PRIMARY KEY, settings TEXT NOT NULL)")
            row = conn.execute("SELECT settings FROM web_ai WHERE id = 1").fetchone()
        settings = json.loads(row["settings"]) if row else {}
        self.active = settings.get("active", "gemini")
        self.models = {"gemini": game.MODELLO, "openai": "gpt-4.1-mini",
                       "anthropic": "claude-sonnet-4-6", "mistral": "mistral-small-latest"}
        self.models.update(settings.get("models", {}))

    def path(self, provider):
        base = Path(self.game.KEY_FILE)
        return base if provider == "gemini" else base.with_name(f".{provider}_api_key")

    def _env_names(self, provider):
        if provider == "anthropic":
            return ("CLAUDE_API_KEY", "ANTHROPIC_API_KEY")
        if provider == "openai":
            return ("OPEN_API_KEY", "OPENAI_API_KEY")
        if provider == "mistral":
            return ("MISTRAL_API_KEY",)
        return (provider.upper() + "_API_KEY",)

    def credential(self, provider):
        path = self.path(provider)
        saved = path.read_text(encoding="utf-8").strip() if path.is_file() else ""
        override = getattr(self.game, "API_KEY_ATTIVA", "") if provider == "gemini" else ""
        if override and override != saved:
            return override, "argomento"
        if saved:
            return saved, "file"
        for env_name in self._env_names(provider):
            value = os.getenv(env_name, "").strip()
            if value:
                return value, f"variabile d'ambiente {env_name}"
        return "", "non configurata"

    def current(self):
        with self.lock:
            return Config(self.active, self.models[self.active], self.credential(self.active)[0])

    def status(self):
        with self.lock:
            providers = {}
            for name, model in self.models.items():
                secret, source = self.credential(name)
                masked = "…" + secret[-4:] if len(secret) > 8 else "****" if secret else ""
                providers[name] = dict(configured=bool(secret), source=source, masked=masked, model=model)
            return dict(active=self.active, providers=providers, **providers[self.active])

    def save(self, data):
        with self.lock:
            name = data.get("provider", "gemini")
            if not isinstance(name, str) or name not in self.models:
                raise ValueError("Provider IA non valido.")
            model = data.get("model", self.models[name])
            if not isinstance(model, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:-]{0,119}", model):
                raise ValueError("Identificativo del modello non valido.")
            key = data.get("api_key", "")
            if not isinstance(key, str) or (key and not re.fullmatch(r"[!-~]{1,2048}", key)):
                raise ValueError("Chiave API non valida.")
            path = self.path(name)
            if data.get("remove") is True or ("provider" not in data and not key):
                path.unlink(missing_ok=True)
                if name == "gemini":
                    self.game.API_KEY_ATTIVA = ""
                return self.status()
            if key:
                with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w") as tmp:
                    tmp.write(key)
                try:
                    os.replace(tmp.name, path)
                finally:
                    Path(tmp.name).unlink(missing_ok=True)
                if name == "gemini":
                    self.game.API_KEY_ATTIVA = key
            if not self.credential(name)[0]:
                raise ValueError(f"Configura la chiave {name.upper()}_API_KEY prima di attivare il provider.")
            models = {**self.models, name: model}
            with self.conn:
                self.conn.execute(
                    "INSERT INTO web_ai (id, settings) VALUES (1, ?) "
                    "ON CONFLICT(id) DO UPDATE SET settings = excluded.settings",
                    (json.dumps(dict(active=name, models=models)),),
                )
            self.active, self.models = name, models
            return self.status()


def _messaggi_anthropic(messages):
    """Anthropic richiede il primo messaggio user e non accetta prefilling assistant."""
    puliti = []
    for messaggio in messages:
        testo = (messaggio.get("content") or "").strip()
        if not testo:
            continue
        if puliti and puliti[-1]["role"] == messaggio["role"]:
            puliti[-1]["content"] += "\n\n" + testo
        else:
            puliti.append({"role": messaggio["role"], "content": testo})

    if not puliti or puliti[0]["role"] != "user":
        puliti.insert(0, {"role": "user", "content": "Inizia la narrazione."})

    if puliti[-1]["role"] != "user":
        puliti.append({"role": "user", "content": "Continua la narrazione."})

    return puliti


def generate(config, history, system, pdf_path, limit, temperature):
    if pdf_path:
        raise ValueError("Per i PDF scansionati scegli Gemini o usa un modulo con testo estraibile.")
    messages = [{"role": "assistant" if m["role"] == "model" else "user",
                 "content": m["parts"][0]["text"]} for m in history]
    payload = dict(model=config.model, messages=messages, temperature=temperature)
    anthropic = config.provider == "anthropic"
    if anthropic:
        messages = _messaggi_anthropic(messages)
        payload["messages"] = messages
        headers = {"x-api-key": config.secret, "anthropic-version": "2023-06-01"}
        payload.update(system=system, max_tokens=limit)
    else:
        headers = {"Authorization": "Bearer " + config.secret}
        messages.insert(0, {"role": "system", "content": system})
        payload["max_completion_tokens" if config.provider == "openai" else "max_tokens"] = limit
    try:
        response = httpx.post(ENDPOINTS[config.provider], json=payload, headers=headers, timeout=45)
        response.raise_for_status()
        data = response.json()
        if anthropic:
            text = "\n".join(part["text"] for part in data["content"] if part["type"] == "text")
            complete = data["stop_reason"] == "end_turn"
        else:
            choice = data["choices"][0]
            text = choice["message"]["content"]
            complete = choice["finish_reason"] == "stop"
    except httpx.TimeoutException:
        raise ProviderTimeout("Il provider IA non ha risposto in tempo.") from None
    except httpx.HTTPStatusError as exc:
        dettaglio = exc.response.text[:500]
        raise ValueError(
            f"Errore {config.provider} HTTP {exc.response.status_code}: {dettaglio}"
        ) from None
    except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
        raise ValueError("Servizio IA non raggiungibile o risposta non valida.") from None
    if not complete or not isinstance(text, str) or not text.strip():
        raise ValueError("Risposta IA vuota o incompleta. Riprova.")
    return text
