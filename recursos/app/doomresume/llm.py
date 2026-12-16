"""Cliente mínimo do Ollama (LLM local) com saída JSON estruturada."""
from __future__ import annotations

import json
import time
from typing import Any

import requests


class ErroLLM(RuntimeError):
    pass


class Ollama:
    def __init__(self, url: str, modelo: str, temperatura: float = 0.8, contexto: int = 16384):
        self.url = url.rstrip("/")
        self.modelo = modelo
        self.temperatura = temperatura
        self.contexto = contexto

    def verificar(self) -> None:
        try:
            r = requests.get(f"{self.url}/api/tags", timeout=5)
            r.raise_for_status()
        except requests.RequestException as e:
            raise ErroLLM(f"Ollama não respondeu em {self.url}. Ele está aberto? ({e})") from e
        nomes = {m["name"] for m in r.json().get("models", [])}
        if self.modelo not in nomes and f"{self.modelo}:latest" not in nomes:
            raise ErroLLM(f"Modelo '{self.modelo}' não baixado. Rode: ollama pull {self.modelo}")

    def _contexto_para(self, texto: str) -> int:
        """Usa o contexto base (cabe inteiro na VRAM) e só aumenta quando o pedido é grande,
        ex. o plano de uma apostila longa. Contexto maior que a VRAM ainda funciona, só mais lento."""
        necessario = len(texto) // 3 + 3000  # ~3 caracteres por token em PT + espaço para a resposta
        ctx = self.contexto
        while ctx < necessario and ctx < 32768:
            ctx *= 2
        return ctx

    def json(self, sistema: str, usuario: str, esquema: dict[str, Any], tentativas: int = 3) -> dict:
        corpo = {
            "model": self.modelo,
            "messages": [{"role": "system", "content": sistema},
                         {"role": "user", "content": usuario}],
            "stream": False,
            "format": esquema,
            "think": False,
            "keep_alive": "10m",
            "options": {"temperature": self.temperatura,
                        "num_ctx": self._contexto_para(sistema + usuario)},
        }
        ultimo_erro: Exception | None = None
        for tentativa in range(tentativas):
            try:
                r = requests.post(f"{self.url}/api/chat", json=corpo, timeout=900)
                if r.status_code == 400 and "think" in r.text.lower() and "think" in corpo:
                    corpo.pop("think")  # modelo sem modo "pensar" (ex.: Gemma): pede de novo sem a opção
                    r = requests.post(f"{self.url}/api/chat", json=corpo, timeout=900)
                r.raise_for_status()
                return json.loads(r.json()["message"]["content"])
            except (requests.RequestException, json.JSONDecodeError, KeyError) as e:
                ultimo_erro = e
                time.sleep(2 * (tentativa + 1))
        raise ErroLLM(f"Falha ao gerar resposta do LLM: {ultimo_erro}")

    def liberar_vram(self) -> None:
        """Descarrega o modelo da GPU para sobrar VRAM para narração e legendas."""
        try:
            requests.post(f"{self.url}/api/generate",
                          json={"model": self.modelo, "keep_alive": 0}, timeout=30)
        except requests.RequestException:
            pass
