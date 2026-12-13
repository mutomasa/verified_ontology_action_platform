"""実行主体の解決。クライアントが送る actorId は使わない。"""

from collections.abc import Mapping
from typing import Protocol


class AuthenticationError(PermissionError):
    pass


class ActorResolver(Protocol):
    def resolve(self, token: str) -> str:
        """token に対応する Actor ID。対応がなければ AuthenticationError。"""


class StaticTokenActorResolver:
    """ローカル PoC 用の固定 demo token。"""

    def __init__(self, actor_ids_by_token: Mapping[str, str]):
        self._actor_ids = dict(actor_ids_by_token)

    def resolve(self, token: str) -> str:
        try:
            return self._actor_ids[token]
        except KeyError:
            raise AuthenticationError("認証できません") from None
