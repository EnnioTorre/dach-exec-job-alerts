"""Guards repository code and workflows against the retired AI provider."""

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
RETIRED_REFERENCES = (
    "github" + "_models",
    "models.inference.ai." + "azure.com",
    "models.github" + ".ai",
    "permissions: " + "models",
)


def test_retired_endpoint_absent_from_all_repository_code():
    retired_client = REPO_ROOT / ".github" / "scripts" / ("github" + "_models.py")
    assert not retired_client.exists()

    tracked = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
    ).stdout.split(b"\0")

    for raw_path in tracked:
        if not raw_path:
            continue
        path = raw_path.decode("utf-8")
        if not (path.endswith(".py") or path.startswith(".github/workflows/")):
            continue

        source_path = REPO_ROOT / path
        if not source_path.is_file():
            continue

        content = source_path.read_text(encoding="utf-8")
        for reference in RETIRED_REFERENCES:
            assert reference not in content, f"{reference!r} found in {path}"
