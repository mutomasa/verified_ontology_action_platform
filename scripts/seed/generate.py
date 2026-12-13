"""data/seed/*.json と data/fixtures/*.json を生成する。DB には触れない。"""

from pathlib import Path

from backend.domain.snapshot import check_integrity, snapshot_hash
from scripts.seed.files import dump_json, write_seed
from scripts.seed.fixtures import FIXTURES
from scripts.seed.generator import generate_seed

DATA = Path(__file__).resolve().parents[2] / "data"


def main() -> None:
    seed = generate_seed(42)
    check_integrity(seed)
    write_seed(seed, DATA / "seed")
    print(f"seed=42 snapshot hash: {snapshot_hash(seed)}")
    for name, build in FIXTURES.items():
        fixture = build()
        check_integrity(fixture)
        dump_json(fixture.model_dump(mode="json", by_alias=True), DATA / "fixtures" / f"{name}.json")


if __name__ == "__main__":
    main()
