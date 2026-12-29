import json
import os
import subprocess
import sys

import pytest
import scoring_config as S


def _config():
    return {
        "weights": {"location": 0.35, "language": 0.35, "it_relevance": 0.30},
        "distance": {"tiers": [{"max_km": 25, "score": 5.0}], "beyond": 1.8, "unknown": 1.8},
        "language": {"en": 5.0, "de": 3.0, "other": 1.2},
        "role_fit": dict(zip(
            ("it_leadership", "engineering_leadership", "it_ic", "engineering_ic",
             "management_only", "no_signal", "excluded"), (5, 4, 2.5, 2, 1.5, 1, 1), strict=True)),
    }


def _write(tmp_path, cfg):
    path = tmp_path / "scoring.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return str(path)


@pytest.mark.parametrize("weights", [(0.35, 0.35, 0.30), (0.2, 0.3, 0.5),
                                     (0, 0.5, 0.5), (0.333, 0.333, 0.333), (0, 0.5, 0.501)])
def test_weights_valid_and_zero_component(tmp_path, weights):
    cfg = _config()
    cfg["weights"] = dict(zip(cfg["weights"], weights, strict=True))
    assert S.load_scoring_config(_write(tmp_path, cfg)) == cfg


@pytest.mark.parametrize("value", [-0.1, True, False, "0.35", None, float("nan"),
                                  float("inf"), -float("inf"), [], {}])
def test_invalid_weights_name_path_and_total(tmp_path, value):
    cfg = _config()
    cfg["weights"]["location"] = value
    path = _write(tmp_path, cfg)
    with pytest.raises(ValueError, match="weights.location") as error:
        S.load_scoring_config(path)
    assert path in str(error.value)


@pytest.mark.parametrize("weights", [(0.4, 0.4, 0.4), (0, 0, 0), (0.333, 0.333, 0.332)])
def test_invalid_weight_total(tmp_path, weights):
    cfg = _config()
    cfg["weights"] = dict(zip(cfg["weights"], weights, strict=True))
    with pytest.raises(ValueError, match="weights total .*must be 1.00"):
        S.load_scoring_config(_write(tmp_path, cfg))


@pytest.mark.parametrize("section", [None, "weights", "distance", "language", "role_fit"])
@pytest.mark.parametrize("mutation", ["missing", "unexpected", "not_object"])
def test_config_shape_and_json_errors(tmp_path, section, mutation):
    cfg = _config()
    target = cfg if section is None else cfg[section]
    if mutation == "missing":
        target.pop(next(iter(target)))
    elif mutation == "unexpected":
        target["typo"] = 1
    elif section is None:
        cfg = []
    else:
        cfg[section] = []
    with pytest.raises(ValueError):
        S.load_scoring_config(_write(tmp_path, cfg))


@pytest.mark.parametrize("raw", ['{', '{"weights":1,"weights":2}', '{"nested":{"x":1,"x":2}}'])
def test_malformed_or_duplicate_json_names_path(tmp_path, raw):
    path = tmp_path / "bad.json"
    path.write_text(raw)
    with pytest.raises(ValueError) as error:
        S.load_scoring_config(str(path))
    assert str(path) in str(error.value)


def test_missing_file_names_path(tmp_path):
    path = str(tmp_path / "missing.json")
    with pytest.raises(ValueError) as error:
        S.load_scoring_config(path)
    assert path in str(error.value)


@pytest.mark.parametrize("tiers", [None, {}, [{"max_km": 25}], [{"max_km": 25, "score": 5, "x": 1}]])
def test_distance_tier_shape(tmp_path, tiers):
    cfg = _config()
    cfg["distance"]["tiers"] = tiers
    with pytest.raises(ValueError, match="distance.tiers"):
        S.load_scoring_config(_write(tmp_path, cfg))


def test_shipped_config_and_eager_override(tmp_path):
    assert S.load_scoring_config() == S.SCORING_CONFIG
    cfg = _config()
    env = dict(os.environ, SCORING_CONFIG=_write(tmp_path, cfg),
               PYTHONPATH=os.path.dirname(S.__file__))
    result = subprocess.run([sys.executable, "-c",
                             "import scoring_config as s; print(s.SCORING_CONFIG['weights'])"],
                            env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert str(cfg["weights"]) in result.stdout
    cfg["weights"]["location"] = 10**400
    env["SCORING_CONFIG"] = _write(tmp_path, cfg)
    result = subprocess.run([sys.executable, "-c", "import scoring_config"],
                            env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert env["SCORING_CONFIG"] in result.stderr and "weights total" in result.stderr


@pytest.mark.parametrize("tiers", [
    [], [{"max_km": 0, "score": 5}], [{"max_km": -1, "score": 5}],
    [{"max_km": 25, "score": 5}, {"max_km": 25, "score": 4}],
    [{"max_km": 100, "score": 5}, {"max_km": 25, "score": 4}],
    [{"max_km": 25, "score": 4}, {"max_km": 100, "score": 5}],
])
def test_distance_tier_order_and_bounds(tmp_path, tiers):
    cfg = _config()
    cfg["distance"]["tiers"] = tiers
    path = _write(tmp_path, cfg)
    with pytest.raises(ValueError, match="distance.tiers") as error:
        S.load_scoring_config(path)
    assert path in str(error.value)


@pytest.mark.parametrize("field", ["max_km", "score"])
@pytest.mark.parametrize("value", [True, False, None, "3", [], {}, float("nan"),
                                  float("inf"), -float("inf")])
def test_distance_tier_rejects_invalid_numbers(tmp_path, field, value):
    cfg = _config()
    cfg["distance"]["tiers"][0][field] = value
    with pytest.raises(ValueError, match=rf"distance.tiers\[0\].{field}"):
        S.load_scoring_config(_write(tmp_path, cfg))


@pytest.mark.parametrize("field", ["beyond", "unknown"])
@pytest.mark.parametrize("value", [0.99, 5.01, True, False, None, "3", [], {},
                                  float("nan"), float("inf"), -float("inf")])
def test_distance_terminal_scores_reject_invalid_values(tmp_path, field, value):
    cfg = _config()
    cfg["distance"][field] = value
    with pytest.raises(ValueError, match=f"distance.{field}"):
        S.load_scoring_config(_write(tmp_path, cfg))


@pytest.mark.parametrize("value", [0.99, 5.01])
def test_distance_tier_score_range(tmp_path, value):
    cfg = _config()
    cfg["distance"]["tiers"][0]["score"] = value
    with pytest.raises(ValueError, match=r"distance.tiers\[0\].score.*\[1, 5\]"):
        S.load_scoring_config(_write(tmp_path, cfg))


def test_beyond_must_not_exceed_last_tier(tmp_path):
    cfg = _config()
    cfg["distance"]["tiers"] = [{"max_km": 25, "score": 4}, {"max_km": 100, "score": 2}]
    cfg["distance"]["beyond"] = 2.1
    with pytest.raises(ValueError, match=r"distance.beyond.*distance.tiers\[1\].score"):
        S.load_scoring_config(_write(tmp_path, cfg))


@pytest.mark.parametrize("unknown", [1, 5])
def test_unknown_distance_range_without_order_constraint(tmp_path, unknown):
    cfg = _config()
    cfg["distance"] = {"tiers": [{"max_km": 0.5, "score": 4}, {"max_km": 1.5, "score": 4}],
                       "beyond": 4, "unknown": unknown}
    assert S.load_scoring_config(_write(tmp_path, cfg)) == cfg


def test_invalid_distance_fails_eager_import(tmp_path):
    cfg = _config()
    cfg["distance"]["tiers"] = []
    env = dict(os.environ, SCORING_CONFIG=_write(tmp_path, cfg),
               PYTHONPATH=os.path.dirname(S.__file__))
    result = subprocess.run([sys.executable, "-c", "import scoring_config"],
                            env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert env["SCORING_CONFIG"] in result.stderr and "at least one tier" in result.stderr


@pytest.mark.parametrize("section,key", [
    (section, key) for section in ("language", "role_fit") for key in _config()[section]
])
@pytest.mark.parametrize("value", [0.99, 5.01, True, False, None, "3", [], {},
                                  float("nan"), float("inf"), -float("inf"), 10**400])
def test_language_role_values_reject_invalid_scores(tmp_path, section, key, value):
    cfg = _config()
    cfg[section][key] = value
    path = _write(tmp_path, cfg)
    with pytest.raises(ValueError, match=f"{section}.{key}") as error:
        S.load_scoring_config(path)
    assert path in str(error.value)


@pytest.mark.parametrize("language", [{"en": 1, "de": 5, "other": 3},
                                     {"en": 4, "de": 4, "other": 4},
                                     {"en": 5, "de": 4, "other": 1}])
def test_language_values_allow_custom_preference(tmp_path, language):
    cfg = _config()
    cfg["language"] = language
    assert S.load_scoring_config(_write(tmp_path, cfg)) == cfg


@pytest.mark.parametrize("leader", ["it_leadership", "engineering_leadership"])
@pytest.mark.parametrize("contributor", ["it_ic", "engineering_ic"])
@pytest.mark.parametrize("value", [2.5, 3])
def test_role_ordering_and_excluded_bounds(tmp_path, leader, contributor, value):
    cfg = _config()
    cfg["role_fit"].update(it_ic=2, engineering_ic=2)
    cfg["role_fit"][leader] = 2.5
    cfg["role_fit"][contributor] = value
    path = _write(tmp_path, cfg)
    with pytest.raises(ValueError) as error:
        S.load_scoring_config(path)
    assert path in str(error.value)
    assert f"role_fit.{leader}" in str(error.value)
    assert f"role_fit.{contributor}" in str(error.value)


@pytest.mark.parametrize("key", [key for key in _config()["role_fit"] if key != "excluded"])
def test_excluded_must_not_exceed_any_role(tmp_path, key):
    cfg = _config()
    cfg["role_fit"] = {name: 5 for name in cfg["role_fit"]}
    cfg["role_fit"]["excluded"] = 2
    cfg["role_fit"][key] = 1
    with pytest.raises(ValueError, match=rf"role_fit.excluded.*role_fit.{key}"):
        S.load_scoring_config(_write(tmp_path, cfg))


def test_valid_role_levels_allow_equal_excluded_and_independent_management(tmp_path):
    cfg = _config()
    cfg["role_fit"].update(it_leadership=5, engineering_leadership=4,
                           it_ic=1, engineering_ic=1, management_only=5,
                           no_signal=1, excluded=1)
    assert S.load_scoring_config(_write(tmp_path, cfg)) == cfg


@pytest.mark.parametrize("section,key,value", [("language", "de", True),
                                              ("role_fit", "engineering_leadership", 2.5),
                                              ("role_fit", "excluded", 2)])
def test_invalid_language_role_fails_eager_import(tmp_path, section, key, value):
    cfg = _config()
    cfg[section][key] = value
    env = dict(os.environ, SCORING_CONFIG=_write(tmp_path, cfg),
               PYTHONPATH=os.path.dirname(S.__file__))
    result = subprocess.run([sys.executable, "-c", "import scoring_config"],
                            env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert env["SCORING_CONFIG"] in result.stderr and f"{section}.{key}" in result.stderr
