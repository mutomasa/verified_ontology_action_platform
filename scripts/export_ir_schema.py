"""IR の Pydantic モデルから ontology/ir.schema.json を生成する。"""

import json
from pathlib import Path

from backend.ontology.ir import OntologyIR

TARGET = Path(__file__).resolve().parents[1] / "ontology" / "ir.schema.json"

if __name__ == "__main__":
    schema = json.dumps(OntologyIR.model_json_schema(), ensure_ascii=False, indent=2)
    TARGET.write_text(schema + "\n", encoding="utf-8")
    print(f"生成: {TARGET}")
