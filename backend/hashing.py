"""正規化 JSON と SHA-256。snapshot hash と spec hash で共有する。"""

import hashlib
import json


def canonical_hash(value: object) -> str:
    text = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
