"""Stable game experiment assignment and its small domain workflow."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any
from urllib.parse import quote

import requests


BASE_URL = "https://api.infrai.cc"


class InfraiError(RuntimeError):
    """An API envelope rejected a request."""

    def __init__(self, code: str, details: Any, status: int) -> None:
        super().__init__(f"{code}: {details}")
        self.code = code
        self.details = details
        self.status = status


class InfraiClient:
    """Small authenticated REST client with envelope-first response handling."""

    def __init__(self, key: str, session: requests.Session | None = None) -> None:
        self.key = key
        self.session = session or requests.Session()

    def call(self, method: str, path: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        delay = 0.5
        for attempt in range(4):
            response = self.session.request(
                method=method,
                url=f"{BASE_URL}{path}",
                params=params,
                headers={"Authorization": f"Bearer {self.key}"},
                timeout=20,
            )
            envelope = response.json()
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                if response.status_code == 429 and attempt < 3:
                    retry_after = response.headers.get("Retry-After")
                    wait = float(retry_after) if retry_after else delay
                    time.sleep(wait)
                    delay *= 2
                    continue
                raise InfraiError(str(error.get("code", "API_ERROR")), error, response.status_code)
            if response.status_code >= 500 and attempt < 3:
                time.sleep(delay)
                delay *= 2
                continue
            return envelope.get("data") or {}
        raise RuntimeError("request did not complete")


def _flags_get_value(client: InfraiClient, key: str, user_id: str) -> dict[str, Any]:
    return client.call("GET", f"/v1/flags/get_value/{quote(key, safe='')}", {"user_id": user_id})


def _auth_user_get(client: InfraiClient, user_id: str) -> dict[str, Any]:
    return client.call("GET", f"/v1/auth/user/get/{quote(user_id, safe='')}")


infrai = SimpleNamespace(
    flags=SimpleNamespace(get_value=_flags_get_value),
    auth=SimpleNamespace(user=SimpleNamespace(get=_auth_user_get)),
)


@dataclass(frozen=True)
class PlayerAsset:
    player_id: str
    asset_id: str
    moderation_status: str = "pending"


@dataclass(frozen=True)
class LiveEvent:
    event_id: str
    ruleset: str


@dataclass(frozen=True)
class ModerationItem:
    asset_id: str
    queue: str


@dataclass(frozen=True)
class Experience:
    variant: str
    event: LiveEvent
    moderation: tuple[ModerationItem, ...]


def choose_experience(variant: str, asset: PlayerAsset) -> Experience:
    """Turn the resolved experiment variant into a concrete game decision."""
    ruleset = "festival_rules" if variant == "treatment" else "standard_rules"
    queue_name = "priority-moderation" if variant == "treatment" else "standard-moderation"
    return Experience(
        variant=variant,
        event=LiveEvent(event_id="spring-festival", ruleset=ruleset),
        moderation=(ModerationItem(asset_id=asset.asset_id, queue=queue_name),),
    )


def assign_player(client: InfraiClient, user_id: str, flag_key: str, asset: PlayerAsset) -> tuple[dict[str, Any], Experience]:
    player = infrai.auth.user.get(client, user_id)
    resolved = infrai.flags.get_value(client, flag_key, user_id)
    variant = str(resolved.get("variant") or resolved.get("value") or "control")
    return player, choose_experience(variant, asset)


def main() -> None:
    key = os.environ["INFRAI_API_KEY"]
    user_id = os.environ["PLAYER_ID"]
    flag_key = os.environ["INFRAI_FLAG_KEY"]
    asset = PlayerAsset(player_id=user_id, asset_id="crystal_sword")
    player, experience = assign_player(InfraiClient(key), user_id, flag_key, asset)
    print({"player": player, "variant": experience.variant, "event": experience.event.ruleset, "moderation": experience.moderation[0].queue})


if __name__ == "__main__":
    main()

