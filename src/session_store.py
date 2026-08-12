"""
session_store.py — 会话持久化模块
支持将 API 多轮对话历史持久化到本地文件。
"""

import json
import os
import threading
from typing import Any

from src.chain import ChatHistory


class SessionStore:
    def __init__(self, path: str, max_rounds: int = 10):
        self.path = path
        self.max_rounds = max_rounds
        self.sessions: dict[str, ChatHistory] = {}
        self._lock = threading.RLock()
        self.load()

    def load(self) -> None:
        with self._lock:
            if not os.path.exists(self.path):
                self.sessions = {}
                return

            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    raw = json.load(f)
            except (json.JSONDecodeError, OSError):
                self.sessions = {}
                return

            self.sessions.clear()
            for session_id, records in raw.items():
                history = ChatHistory(max_rounds=self.max_rounds)
                if isinstance(records, list):
                    for item in records:
                        role = item.get("role")
                        content = item.get("content", "")
                        if role == "user":
                            history.add_user(content)
                        elif role == "assistant":
                            history.add_ai(content)
                self.sessions[session_id] = history

    def save(self) -> None:
        with self._lock:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            payload: dict[str, list[dict[str, str]]] = {}
            for session_id, history in self.sessions.items():
                payload[session_id] = [
                    {
                        "role": "user" if msg.type == "human" else "assistant",
                        "content": msg.content,
                    }
                    for msg in history.get_messages()
                ]

            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)

    def get(self, session_id: str) -> ChatHistory:
        with self._lock:
            if session_id not in self.sessions:
                self.sessions[session_id] = ChatHistory(max_rounds=self.max_rounds)
            return self.sessions[session_id]

    def clear(self, session_id: str) -> None:
        with self._lock:
            if session_id in self.sessions:
                self.sessions[session_id].clear()
        self.save()

    def list_sessions(self) -> list[str]:
        with self._lock:
            return list(self.sessions.keys())

    def session_count(self) -> int:
        with self._lock:
            return len(self.sessions)
