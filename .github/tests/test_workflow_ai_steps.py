"""Guards Copilot CLI and AI-switch wiring in the scheduled workflow."""

from pathlib import Path

_WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "dach-exec-job-alerts.yml"
_FAILURE_NOTIFY = (
    Path(__file__).resolve().parents[1]
    / "workflows"
    / "dach-exec-job-alerts-failure-notify.yml"
)


def _step_block(text, step_name):
    block = text.split(f"- name: {step_name}", 1)[1].split("\n      - name:", 1)[0]
    return "\n".join(line for line in block.splitlines() if not line.lstrip().startswith("#"))


def test_workflow_grants_copilot_requests_and_drops_models_read():
    text = _WORKFLOW.read_text(encoding="utf-8")
    permissions = text.split("permissions:", 1)[1].split("# Queue", 1)[0]

    assert "copilot-requests: write" in permissions
    assert "models: read" not in permissions


def test_workflow_installs_pinned_copilot_cli_and_not_openai():
    text = _WORKFLOW.read_text(encoding="utf-8")

    assert "npm install --global @github/copilot@1.0.109" in text
    assert 'node-version: "20"' in text
    install_block = text.split("name: Install dependencies", 1)[1].split("- name:", 1)[0]
    assert "openai" not in install_block


def test_ai_switch_defaults_off_from_repo_variable():
    text = _WORKFLOW.read_text(encoding="utf-8")

    assert "AI_ENRICHMENT: ${{ inputs.ai_enabled && 'on' || vars.AI_ENRICHMENT || 'off' }}" in text
    assert "AI_MODEL: gpt-6-luna" in text
    assert text.count("COPILOT_GITHUB_TOKEN: ${{ secrets.COPILOT_GITHUB_TOKEN }}") == 3
    assert text.count("GITHUB_TOKEN: ${{ github.token }}") == 3


def test_dispatch_input_enables_ai_for_one_run():
    text = _WORKFLOW.read_text(encoding="utf-8")
    dispatch = text.split("workflow_dispatch:", 1)[1].split("\npermissions:", 1)[0]

    assert "ai_enabled:" in dispatch
    assert "force_thin_suggestions:" in dispatch
    assert dispatch.count("type: boolean") == 2
    assert dispatch.count("default: false") == 2
    assert "AI_ENRICHMENT: ${{ inputs.ai_enabled && 'on'" in text
    assert "AI_FORCE_THIN: ${{ inputs.force_thin_suggestions }}" in text


def test_mcp_noop_steps_removed_single_suggestion_path():
    text = _WORKFLOW.read_text(encoding="utf-8")

    assert "name: MCP source suggestions (optional)" not in text
    assert "name: Detect MCP suggestions output" not in text
    assert "detect_mcp_suggestions" not in text
    assert text.count("run: python .github/scripts/ai_suggest_sources.py") == 1


def test_workflow_triggers_remain_schedule_and_dispatch_only():
    text = _WORKFLOW.read_text(encoding="utf-8")
    triggers = text.split("permissions:", 1)[0]

    assert "  schedule:" in triggers
    assert "  workflow_dispatch:" in triggers
    assert "pull_request:" not in triggers
    assert "\n  push:" not in triggers


def test_ai_steps_have_no_continue_on_error():
    text = _WORKFLOW.read_text(encoding="utf-8")
    for name in (
        "AI pre-rank enrichment (optional)",
        "AI source suggestions (if results thin)",
        "AI enrichment (optional)",
    ):
        assert "continue-on-error" not in _step_block(text, name)


def test_digest_step_has_no_always_condition():
    text = _WORKFLOW.read_text(encoding="utf-8")
    digest_step = _step_block(text, "Create digest issue")

    assert "if: always()" not in digest_step


def test_all_ai_steps_share_identical_failure_handling():
    text = _WORKFLOW.read_text(encoding="utf-8")
    for name in (
        "AI pre-rank enrichment (optional)",
        "AI source suggestions (if results thin)",
        "AI enrichment (optional)",
    ):
        block = _step_block(text, name)
        assert "continue-on-error" not in block
        assert "COPILOT_GITHUB_TOKEN: ${{ secrets.COPILOT_GITHUB_TOKEN }}" in block
        assert "GITHUB_TOKEN: ${{ github.token }}" in block


def test_scrape_extra_keeps_continue_on_error():
    text = _WORKFLOW.read_text(encoding="utf-8")
    scrape_step = _step_block(text, "Scrape extra sources (second pass)")

    assert "continue-on-error: true" in scrape_step


def test_failure_notify_links_run_and_gives_ai_guidance():
    text = _FAILURE_NOTIFY.read_text(encoding="utf-8")

    assert 'echo "- Run: ${run_url}"' in text
    assert "inspect its error in the run log above" in text
    assert "wait for the monthly reset or set AI_ENRICHMENT=off" in text
    assert "check the copilot-requests permission" in text
    assert "COPILOT_GITHUB_TOKEN secret" in text


def test_failure_notify_has_no_retired_capi_wording():
    text = _FAILURE_NOTIFY.read_text(encoding="utf-8")

    assert "CAPI" not in text
    assert "different engine/quota source" not in text


def test_failure_notify_guides_unclassified_ai_failure():
    text = _FAILURE_NOTIFY.read_text(encoding="utf-8")

    assert "If the AI error is unclassified" in text
    assert "check Copilot usage and billing" in text
