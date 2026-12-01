"""Guards pipeline scripts and workflows against the retired AI provider."""

from pathlib import Path

GITHUB_DIR = Path(__file__).resolve().parents[1]
RETIRED_REFERENCES = (
    "github_models",
    "models.inference.ai.azure.com",
    "models.github.ai",
    "permissions: models",
)


def test_github_models_module_removed():
    assert not (GITHUB_DIR / "scripts" / "github_models.py").exists()


def test_no_pipeline_script_or_workflow_references_retired_endpoint():
    files = [
        *GITHUB_DIR.joinpath("scripts").rglob("*.py"),
        *(path for path in GITHUB_DIR.joinpath("workflows").glob("*") if path.is_file()),
    ]

    for path in files:
        content = path.read_text(encoding="utf-8")
        for reference in RETIRED_REFERENCES:
            assert reference not in content, f"{reference!r} found in {path}"
