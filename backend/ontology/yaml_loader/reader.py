"""YAML の安全な読込。任意オブジェクト生成と重複キーを拒否する。"""

import hashlib
from dataclasses import dataclass
from pathlib import Path

import yaml

from backend.ontology.ir import OntologyError


class _StrictLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)
            if key in seen:
                raise OntologyError(f"重複キー '{key}' ({key_node.start_mark})")
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


@dataclass(frozen=True)
class SourceFile:
    name: str
    content: str

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.content.encode("utf-8")).hexdigest()

    def parse(self) -> object:
        try:
            return yaml.load(self.content, Loader=_StrictLoader)  # noqa: S506 (SafeLoader 派生)
        except (yaml.YAMLError, TypeError) as error:
            raise OntologyError(f"{self.name}: {error}") from error


def read_source(directory: Path, name: str) -> SourceFile:
    try:
        return SourceFile(name, (directory / name).read_text(encoding="utf-8"))
    except OSError as error:
        raise OntologyError(f"原本を読めません: {name}") from error
