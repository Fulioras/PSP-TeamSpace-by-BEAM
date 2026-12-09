import os
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from teamspace.main import create_app  # noqa: E402

METHODS = {"get", "post", "patch", "put", "delete"}
EXCLUDED = {"/devices", "/devices/{deviceId}"}


def operations(paths: dict, prefix: str = "") -> set[tuple[str, str]]:
    return {(method.upper(), path.removeprefix(prefix)) for path, item in paths.items() for method in item if method in METHODS}


def main() -> int:
    contract_file = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "openapi.yaml")
    contract = yaml.safe_load(contract_file.read_text(encoding="utf-8"))
    expected = {op for op in operations(contract["paths"]) if op[1] not in EXCLUDED}
    actual = operations(create_app(background_jobs=False).openapi()["paths"], "/api/v1")
    missing, extra = sorted(expected - actual), sorted(actual - expected)
    for method, path in missing:
        print(f"missing: {method} {path}")
    for method, path in extra:
        print(f"not in contract: {method} {path}")
    print(f"{len(expected & actual)} of {len(expected)} contract operations implemented")
    return 1 if missing or extra else 0


if __name__ == "__main__":
    sys.exit(main())
