"""data/seed/*.json の読み書き。1コレクション1ファイル。"""

import json
from pathlib import Path

from backend.domain.snapshot import KEYS, Snapshot

SEED_FILES = tuple(f"{name}.json" for name in KEYS)


def dump_json(value: object, path: Path) -> None:
    text = json.dumps(value, ensure_ascii=False, indent=2)
    path.write_text(text + "\n", encoding="utf-8")


def write_seed(snapshot: Snapshot, directory: Path) -> None:
    for name in KEYS:
        entities = [e.model_dump(mode="json", by_alias=True) for e in getattr(snapshot, name)]
        dump_json(entities, directory / f"{name}.json")


def read_seed(directory: Path) -> Snapshot:
    return Snapshot(**{
        name: json.loads((directory / f"{name}.json").read_text(encoding="utf-8"))
        for name in KEYS
    })
