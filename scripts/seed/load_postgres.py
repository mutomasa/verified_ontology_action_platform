"""data/seed を yaml-pg（yaml_demo）へ投入する管理コマンド。既存データは上書きしない。"""

import sys
from pathlib import Path

from sqlalchemy import create_engine

from backend.domain.snapshot import snapshot_hash
from backend.ontology.yaml_loader import compile_yaml_ontology, read_yaml_sources
from backend.repositories.postgres import AlreadySeededError, seed_database
from backend.settings import Settings
from scripts.seed.consistency import check_skill_hierarchy
from scripts.seed.files import read_seed

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "yaml_demo"


def main() -> int:
    sources = read_yaml_sources(ROOT / "ontology" / "yaml")
    ontology = compile_yaml_ontology(sources)
    snapshot = read_seed(ROOT / "data" / "seed")
    check_skill_hierarchy(snapshot, ontology.policies)
    try:
        seed_database(
            create_engine(Settings().postgres_url()), SCHEMA, snapshot, ontology, sources
        )
    except AlreadySeededError as error:
        print(f"中止: {error}。初期化するには make reset CONFIRM=yes の後に make seed",
              file=sys.stderr)
        return 1
    print(f"{SCHEMA} に投入しました。snapshot hash: {snapshot_hash(snapshot)}")
    print("他の5構成は未実装です（Phase 4）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
