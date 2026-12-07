"""
Unit tests for the shared location primitives in `locations.py`.

Covers the Story 1 surface:
  - clean_location_parts: trailing-separator / empty-part handling, filter-list
    rejection, and UI/junk-token stripping (BAC-4)
  - _is_out_of_geo: DACH + South Tyrol are in-geography, others are not (BAC-6)

and the Story 2 surface:
  - _geocode_address: Nominatim addressdetails resolution, graceful degradation,
    per-place cache, and per-run budget (BAC-3, BAC-9)

Pure functions need no mocking; the geocode tests mock `locations.requests.get`.
"""

import locations
import pytest


class _FakeResp:
    def __init__(self, status, payload):
        self.status_code = status
        self._payload = payload

    def json(self):
        return self._payload


@pytest.fixture(autouse=True)
def _reset_location_geocode_state(monkeypatch):
    # Keep the geocode tests hermetic and fast: geocoding on, no disk, fresh
    # budget/cache, and the >=1 req/s rate-limiter sleep neutralised.
    monkeypatch.setenv("RANK_GEOCODE", "true")
    monkeypatch.setenv("LOCATION_CACHE_PATH", "")  # never touch disk unless a test opts in
    monkeypatch.setattr(locations, "_loc_geocode_used", 0)
    monkeypatch.setattr(locations, "_last_loc_geocode_ts", 0.0)
    monkeypatch.setattr(locations.time, "sleep", lambda *a, **k: None)
    locations._LOCATION_CACHE.clear()


class TestCleanLocationParts:
    def test_cleaner_strips_trailing_separators_and_empty_parts(self):
        assert locations.clean_location_parts("Wien,") == ["Wien"]
        assert locations.clean_location_parts("Graz,, ") == ["Graz"]

    def test_cleaner_rejects_filter_list_with_many_places(self):
        filter_list = (
            "Wien, Niederösterreich, Oberösterreich, Steiermark, Tirol, "
            "Kärnten, Salzburg, Vorarlberg, Burgenland, Berlin"
        )
        assert locations.clean_location_parts(filter_list) == []

    def test_cleaner_drops_ui_junk_tokens(self):
        parts = locations.clean_location_parts("San Francisco, CASuche erweitern")
        assert all("suche erweitern" not in p.lower() for p in parts)
        assert "CA" in parts

    def test_cleaner_preserves_bare_job_and_search_tokens(self):
        # Only multi-word UI phrases are stripped; bare "Jobs"/"Suche" are kept
        # so legitimate place/title text is never corrupted (reconciled BAC-4).
        assert locations.clean_location_parts("Engineering Jobs, Wien") == ["Engineering Jobs", "Wien"]
        assert locations.clean_location_parts("Suche, Graz") == ["Suche", "Graz"]


class TestIsOutOfGeo:
    def test_is_out_of_geo_true_for_non_dach_country(self):
        assert locations._is_out_of_geo("USA") is True
        assert locations._is_out_of_geo("Italien") is True

    def test_is_out_of_geo_false_for_dach_and_south_tyrol(self):
        assert locations._is_out_of_geo("Österreich") is False
        assert locations._is_out_of_geo("Italien", "Südtirol") is False


class TestGeocodeAddressDetails:
    def test_addressdetails_resolves_region_country_coords_for_place(self, monkeypatch):
        payload = [{
            "lat": "47.0707", "lon": "15.4395",
            "class": "place", "type": "city",
            "address": {"city": "Graz", "state": "Steiermark", "country": "Österreich"},
        }]
        monkeypatch.setattr(locations.requests, "get", lambda *a, **k: _FakeResp(200, payload))
        assert locations._geocode_address("Graz") == {
            "place": "Graz", "region": "Steiermark", "country": "Österreich", "coords": (47.0707, 15.4395),
            "result_class": "place", "result_type": "city",
        }

    def test_geocode_failure_degrades_to_none(self, monkeypatch):
        def _raise(*a, **k):
            raise locations.requests.RequestException("boom")

        monkeypatch.setattr(locations.requests, "get", _raise)
        assert locations._geocode_address("Nowhere") is None

        monkeypatch.setattr(locations.requests, "get", lambda *a, **k: _FakeResp(500, []))
        assert locations._geocode_address("Elsewhere") is None

        monkeypatch.setattr(locations.requests, "get", lambda *a, **k: _FakeResp(200, []))
        assert locations._geocode_address("Empty") is None

    def test_location_cache_round_trip_persists_hits_and_misses(self, monkeypatch, tmp_path):
        path = tmp_path / "location_cache.json"
        monkeypatch.setenv("LOCATION_CACHE_PATH", str(path))
        locations._LOCATION_CACHE.clear()
        hit = {
            "place": "Graz", "region": "Steiermark", "country": "Österreich",
            "coords": (47.0707, 15.4395), "result_class": "place", "result_type": "city",
        }
        locations._LOCATION_CACHE["graz"] = hit
        locations._LOCATION_CACHE["nowhere"] = None  # negative cache entry
        locations.save_location_cache()

        locations._LOCATION_CACHE.clear()
        locations.load_location_cache()
        assert locations._LOCATION_CACHE["graz"] == hit
        assert locations._LOCATION_CACHE["nowhere"] is None  # miss survives the round-trip

    def test_addressdetails_cached_place_makes_no_second_call(self, monkeypatch):
        def _boom(*a, **k):
            raise AssertionError("network called for a cached place")

        cached = {
            "place": "Graz", "region": "Steiermark", "country": "Österreich",
            "coords": (47.0707, 15.4395), "result_class": "place", "result_type": "city",
        }
        locations._LOCATION_CACHE["graz"] = cached
        monkeypatch.setattr(locations.requests, "get", _boom)
        assert locations._geocode_address("Graz") == cached

    def test_addressdetails_respects_per_run_budget(self, monkeypatch):
        monkeypatch.setenv("LOCATION_GEOCODE_MAX", "1")
        calls = {"n": 0}

        def _get(*a, **k):
            calls["n"] += 1
            query = k["params"]["q"]
            payload = [{
                "lat": "48.2082", "lon": "16.3738", "class": "place", "type": "city",
                "address": {"city": query, "state": "Wien", "country": "Österreich"},
            }]
            return _FakeResp(200, payload)

        monkeypatch.setattr(locations.requests, "get", _get)
        first = locations._geocode_address("CityA")
        second = locations._geocode_address("CityB")
        assert first is not None
        assert second is None  # budget of 1 exhausted
        assert calls["n"] == 1  # no second network call

    def test_south_tyrol_maps_to_suedtirol(self, monkeypatch):
        payload = [{
            "lat": "46.4983", "lon": "11.3548",
            "class": "place", "type": "town",
            "address": {
                "city": "Bozen", "state": "Trentino-Alto Adige/Südtirol",
                "country": "Italien", "country_code": "it",
            },
        }]
        monkeypatch.setattr(locations.requests, "get", lambda *a, **k: _FakeResp(200, payload))
        rec = locations._geocode_address("Bozen")
        assert rec["region"] == "Südtirol"
        assert rec["country"] == "Italien"
        assert locations._is_out_of_geo(rec["country"], rec["region"]) is False

    def test_lookup_result_name_mismatch_rejected(self, monkeypatch):
        responses = {
            "Graz": [{
                "lat": "47.5", "lon": "13.5", "class": "place", "type": "town",
                "address": {"town": "Guntersblum", "state": "Rheinland-Pfalz", "country": "Deutschland"},
            }],
            "Town": [{
                "lat": "47.5", "lon": "13.5", "class": "amenity", "type": "restaurant",
                "address": {"city": "Town", "state": "Steiermark", "country": "Österreich"},
            }],
        }
        monkeypatch.setattr(
            locations.requests, "get",
            lambda *a, **k: _FakeResp(200, responses[k["params"]["q"]]),
        )

        assert locations._geocode_address("Graz") is None
        assert locations._geocode_address("Town") is None

        locations._LOCATION_CACHE["remote"] = {
            "place": "Saarbrücken", "region": "Saarland", "country": "Deutschland",
            "coords": (49.24, 6.99), "result_class": "place", "result_type": "city",
        }
        assert locations._geocode_address("remote") is None


class TestNormalizeLocation:
    def test_non_place_text_yields_placeholder(self, monkeypatch):
        calls = []

        def geocode(part):
            calls.append(part)
            return {
                "place": "Graz", "region": "Steiermark", "country": "Österreich",
                "coords": (47.0707, 15.4395),
            }

        monkeypatch.setattr(locations, "_geocode_address", geocode)
        unknown = locations._placeholder_location()
        for value in ("remote", "Home-Office", "bundesweit", "Europäische Union", "EU", "EEA", "EMEA", "DACH"):
            assert locations.normalize_location(value) == unknown
        assert calls == []

        result = locations.normalize_location("Graz (hybrid)")
        assert result["place"] == "Graz"
        assert calls == ["Graz"]

    def test_country_kept_from_mixed_text(self, monkeypatch):
        calls = []
        payload = [{
            "lat": "51.2", "lon": "10.4", "class": "boundary", "type": "administrative",
            "address": {"country": "Deutschland"},
        }]

        def get(*args, **kwargs):
            calls.append(kwargs["params"]["q"])
            return _FakeResp(200, payload)

        monkeypatch.setattr(locations.requests, "get", get)
        result = locations.normalize_location("Germany (hybrid)")

        assert result["place"] == locations.PLACEHOLDER
        assert result["region"] == locations.PLACEHOLDER
        assert result["country"] == "Deutschland"
        assert calls == ["Germany"]

    def test_normalize_builds_place_region_country_display(self, monkeypatch):
        rec = {"place": "Wels", "region": "Oberösterreich", "country": "Österreich", "coords": (48.1575, 14.0289)}
        monkeypatch.setattr(locations, "_geocode_address", lambda p: rec)
        result = locations.normalize_location("Wels,")
        assert result["display"] == "Wels, Oberösterreich, Österreich"
        assert result["place"] == "Wels"
        assert result["region"] == "Oberösterreich"
        assert result["country"] == "Österreich"
        assert result["coords"] == (48.1575, 14.0289)

    def test_normalize_uses_placeholder_for_unknown_parts(self, monkeypatch):
        rec = {"place": locations.PLACEHOLDER, "region": "Steiermark", "country": "Österreich", "coords": (47.07, 15.44)}
        monkeypatch.setattr(locations, "_geocode_address", lambda p: rec)
        result = locations.normalize_location("Steiermark")
        assert result["display"] == f"{locations.PLACEHOLDER}, Steiermark, Österreich"
        assert result["place"] == locations.PLACEHOLDER

    def test_normalize_multi_place_picks_closest_to_vienna(self, monkeypatch):
        records = {
            "thalheim bei wels": {"place": "Thalheim bei Wels", "region": "Oberösterreich", "country": "Österreich", "coords": (48.1619, 14.0186)},
            "wien": {"place": "Wien", "region": "Wien", "country": "Österreich", "coords": (48.2082, 16.3738)},
        }
        monkeypatch.setattr(locations, "_geocode_address", lambda p: records[p.strip().lower()])
        result = locations.normalize_location("Thalheim bei Wels, Wien")
        assert result["place"] == "Wien"
        assert result["coords"] == (48.2082, 16.3738)
        assert result["display"] == "Wien, Wien, Österreich"

    def test_hierarchical_location_keeps_stated_city(self, monkeypatch):
        graz = {"place": "Graz", "region": "Steiermark", "country": "Österreich", "coords": (47.0707, 15.4395)}
        region = {"place": locations.PLACEHOLDER, "region": "Steiermark", "country": "Österreich", "coords": (47.2, 15.3)}
        country = {"place": locations.PLACEHOLDER, "region": locations.PLACEHOLDER, "country": "Österreich", "coords": (47.6, 14.1)}
        records = {"Graz": graz, "Steiermark": region, "Österreich": country}
        monkeypatch.setattr(locations, "_geocode_address", lambda part: records[part])

        result = locations.normalize_location("Graz, Steiermark, Österreich")

        assert result == {
            "place": "Graz",
            "region": "Steiermark",
            "country": "Österreich",
            "coords": (47.0707, 15.4395),
            "display": "Graz, Steiermark, Österreich",
        }

    def test_distance_measured_from_stated_city_hamburg(self, monkeypatch):
        hamburg = {"place": "Hamburg", "region": "Hamburg", "country": "Deutschland", "coords": (53.5511, 9.9937)}
        country = {"place": locations.PLACEHOLDER, "region": locations.PLACEHOLDER, "country": "Deutschland", "coords": (51.2, 10.4)}
        records = {"Hamburg": hamburg, "Deutschland": country}
        monkeypatch.setattr(locations, "_geocode_address", lambda part: records[part])

        result = locations.normalize_location("Hamburg, Deutschland")

        assert result["coords"] == hamburg["coords"]
        distance = locations._haversine_km(48.2082, 16.3738, *result["coords"])
        assert distance == pytest.approx(744, abs=5)

    def test_hierarchical_selection_uses_first_resolved_place(self, monkeypatch):
        region = {"place": locations.PLACEHOLDER, "region": "Steiermark", "country": "Österreich", "coords": (47.2, 15.3)}
        country = {"place": locations.PLACEHOLDER, "region": locations.PLACEHOLDER, "country": "Österreich", "coords": (48.2, 16.3)}
        records = {"Graz": None, "Steiermark": region, "Österreich": country}
        monkeypatch.setattr(locations, "_geocode_address", lambda part: records[part])

        result = locations.normalize_location("Graz, Steiermark, Österreich")

        assert result["region"] == "Steiermark"
        assert result["coords"] == region["coords"]

    def test_hierarchy_uses_no_extra_geocode_calls(self, monkeypatch):
        record = {"place": "Graz", "region": "Steiermark", "country": "Österreich", "coords": (47.0707, 15.4395)}
        calls = []

        def geocode(part):
            calls.append(part)
            return record

        monkeypatch.setattr(locations, "_geocode_address", geocode)
        locations.normalize_location(" Graz , Steiermark, Österreich ")

        assert calls == ["Graz", "Steiermark", "Österreich"]

    def test_city_state_region_is_city_name(self, monkeypatch):
        records = {
            "Wien": {"place": "Wien", "region": locations.PLACEHOLDER, "country": "Österreich", "coords": (48.2082, 16.3738)},
            "Berlin": {"place": "Berlin", "region": locations.PLACEHOLDER, "country": "Deutschland", "coords": (52.52, 13.405)},
            "Hamburg": {"place": "Hamburg", "region": locations.PLACEHOLDER, "country": "Deutschland", "coords": (53.5511, 9.9937)},
            "Bremen": {"place": "Bremen", "region": "Bremen", "country": "Deutschland", "coords": (53.0793, 8.8017)},
            "Basel": {"place": "Basel", "region": "Basel-Stadt", "country": "Schweiz", "coords": (47.5596, 7.5886)},
            "Linz": {"place": "Linz", "region": locations.PLACEHOLDER, "country": "Österreich", "coords": (48.3069, 14.2858)},
        }
        monkeypatch.setattr(locations, "_geocode_address", lambda part: records[part])

        assert locations.normalize_location("Wien")["region"] == "Wien"
        assert locations.normalize_location("Berlin")["region"] == "Berlin"
        assert locations.normalize_location("Hamburg")["region"] == "Hamburg"
        assert locations.normalize_location("Bremen")["region"] == "Bremen"
        assert locations.normalize_location("Basel")["region"] == "Basel-Stadt"
        assert locations.normalize_location("Linz")["region"] == locations.PLACEHOLDER

    def test_genuine_alternatives_pick_closest_to_vienna(self, monkeypatch):
        records = {
            "graz": {"place": "Graz", "region": "Steiermark", "country": "Österreich", "coords": (47.0707, 15.4395)},
            "wien": {"place": "Wien", "region": "Wien", "country": "Österreich", "coords": (48.2082, 16.3738)},
            "österreich": {"place": locations.PLACEHOLDER, "region": locations.PLACEHOLDER, "country": "Österreich", "coords": (48.2, 16.3)},
        }
        monkeypatch.setattr(locations, "_geocode_address", lambda part: records[part.strip().lower()])

        result = locations.normalize_location("Graz, Wien, Österreich")

        assert result["place"] == "Wien"
        assert result["coords"] == records["wien"]["coords"]

    def test_already_correct_locations_unchanged(self, monkeypatch):
        records = {
            "München": {"place": "München", "region": "Bayern", "country": "Deutschland", "coords": (48.1351, 11.582)},
            "Zürich": {"place": "Zürich", "region": "Zürich", "country": "Schweiz", "coords": (47.3769, 8.5417)},
        }
        monkeypatch.setattr(locations, "_geocode_address", lambda part: records[part])

        assert locations.normalize_location("München")["display"] == "München, Bayern, Deutschland"
        assert locations.normalize_location("München")["coords"] == records["München"]["coords"]
        assert locations.normalize_location("Zürich")["display"] == "Zürich, Zürich, Schweiz"
        assert locations.normalize_location("Zürich")["coords"] == records["Zürich"]["coords"]

    def test_normalize_two_spellings_same_place_identical_output(self, monkeypatch):
        vienna = {"place": "Wien", "region": "Wien", "country": "Österreich", "coords": (48.2082, 16.3738)}
        monkeypatch.setattr(locations, "_geocode_address", lambda p: vienna)
        a = locations.normalize_location("Wien,")
        b = locations.normalize_location("Vienna, Austria")
        assert a == b
        assert a["display"] == "Wien, Wien, Österreich"

    def test_normalize_out_of_geo_place_flagged(self, monkeypatch):
        sf = {"place": "San Francisco", "region": "California", "country": "USA", "coords": (37.7749, -122.4194)}
        monkeypatch.setattr(locations, "_geocode_address", lambda p: sf)
        result = locations.normalize_location("San Francisco, CA")
        assert result["country"] == "USA"
        assert locations._is_out_of_geo(result["country"], result["region"]) is True

    def test_normalize_degrades_to_placeholder_when_nothing_resolves(self, monkeypatch):
        placeholder = {
            "place": locations.PLACEHOLDER, "region": locations.PLACEHOLDER,
            "country": locations.PLACEHOLDER, "coords": None,
            "display": f"{locations.PLACEHOLDER}, {locations.PLACEHOLDER}, {locations.PLACEHOLDER}",
        }
        # Nothing resolves (resolver returns None) -> placeholder, never raises.
        monkeypatch.setattr(locations, "_geocode_address", lambda p: None)
        assert locations.normalize_location("Someplace") == placeholder
        # A filter/facet list (> MAX_LOCATION_PARTS) is rejected by the cleaner first (digest #121 role #4).
        filter_list = (
            "Steiermark,Wien,Vorarlberg,Kärnten,Niederösterreich,Burgenland,"
            "Tirol,Salzburg,Österreich,Oberösterreich,"
        )
        assert locations.normalize_location(filter_list) == placeholder

    def test_normalize_prefers_in_geo_over_closer_out_of_geo(self, monkeypatch):
        # Bratislava (out-of-geo, ~55 km from Vienna) must lose to Graz (in-geo, ~145 km).
        records = {
            "bratislava": {"place": "Bratislava", "region": "Bratislavský kraj", "country": "Slowakei", "coords": (48.1486, 17.1077)},
            "graz": {"place": "Graz", "region": "Steiermark", "country": "Österreich", "coords": (47.0707, 15.4395)},
        }
        monkeypatch.setattr(locations, "_geocode_address", lambda p: records[p.strip().lower()])
        result = locations.normalize_location("Bratislava, Graz")
        assert result["place"] == "Graz"
        assert result["country"] == "Österreich"
