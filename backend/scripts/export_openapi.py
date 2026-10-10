"""Writes the OpenAPI contract to contracts/openapi.json (the frontend client is generated from it).
CI re-runs this and fails if the committed file differs."""

import json
from pathlib import Path

from app.main import app

out = Path(__file__).resolve().parents[2] / "contracts" / "openapi.json"
out.write_text(json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
print(f"wrote {out}")
