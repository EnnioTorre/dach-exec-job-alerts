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

import json

import locations
import pytest
import rank_jobs


class _FakeResp:
    def __init__(self, status, payload):
        self.status_code = status
        self._payload = payload

    def json(self):
        if isinstance(self._payload, BaseException):
            raise self._payload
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

    def test_lookup_retried_then_succeeds_hoexter(self, monkeypatch):
        calls = {"n": 0}
        payload = [{
            "lat": "51.8014", "lon": "9.9356", "class": "place", "type": "town",
            "address": {"town": "Höxter", "state": "Nordrhein-Westfalen", "country": "Deutschland"},
        }]

        def get(*args, **kwargs):
            calls["n"] += 1
            if calls["n"] == 1:
                raise locations.requests.Timeout("temporary timeout")
            return _FakeResp(200, payload)

        monkeypatch.setattr(locations.requests, "get", get)
        record = locations._geocode_address("Höxter")

        assert record["place"] == "Höxter"
        assert calls["n"] == 2
        assert locations._loc_geocode_used == 1
        assert locations._LOCATION_CACHE["höxter"] == record

    def test_failed_lookup_not_cached(self, monkeypatch):
        def offline(*args, **kwargs):
            raise locations.requests.RequestException("offline")

        monkeypatch.setattr(locations.requests, "get", offline)

        with pytest.raises(locations.GeocodeUnavailable):
            locations._geocode_address("Nowhere")
        assert "nowhere" not in locations._LOCATION_CACHE

        locations._loc_geocode_used = 0
        with pytest.raises(locations.GeocodeUnavailable):
            locations._geocode_country_classification(["Austin", "TX"])
        assert "country-classification:austin tx" not in locations._LOCATION_CACHE

    @pytest.mark.parametrize("response", [
        _FakeResp(429, []),
        _FakeResp(503, []),
        _FakeResp(200, ValueError("invalid JSON")),
        _FakeResp(200, {"unexpected": "object"}),
        _FakeResp(200, [{"address": {"city": "Wien"}}]),
    ])
    def test_outage_responses_retry_then_raise_without_caching(self, monkeypatch, response):
        calls = {"n": 0}

        def get(*args, **kwargs):
            calls["n"] += 1
            return response

        monkeypatch.setattr(locations.requests, "get", get)
        with pytest.raises(locations.GeocodeUnavailable):
            locations._geocode_address("Failure")
        assert calls["n"] == locations._LOCATION_GEOCODE_MAX_ATTEMPTS
        assert "failure" not in locations._LOCATION_CACHE

    def test_legitimate_miss_is_cached(self, monkeypatch):
        calls = []

        def get(*args, **kwargs):
            calls.append(kwargs["params"]["q"])
            return _FakeResp(200 if len(calls) == 1 else 404, [])

        monkeypatch.setattr(locations.requests, "get", get)
        assert locations._geocode_address("Empty") is None
        assert locations._geocode_address("Empty") is None
        assert locations._geocode_address("Missing") is None
        assert locations._geocode_address("Missing") is None
        assert calls == ["Empty", "Missing"]

    def test_budget_skips_are_not_cached(self, monkeypatch):
        monkeypatch.setenv("LOCATION_GEOCODE_MAX", "0")
        assert locations._geocode_address("Skipped") is None
        assert locations._geocode_country_classification(["Austin", "TX"]) is None
        assert locations._LOCATION_CACHE == {}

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
        stored = json.loads(path.read_text(encoding="utf-8"))
        assert stored == {"version": 3, "places": {
            "graz": {"place": "Graz", "region": "Steiermark", "country": "Österreich",
                     "lat": 47.0707, "lon": 15.4395, "result_class": "place", "result_type": "city"},
            "nowhere": None,
        }}

        locations._LOCATION_CACHE.clear()
        locations.load_location_cache()
        assert locations._LOCATION_CACHE["graz"] == hit
        assert locations._LOCATION_CACHE["nowhere"] is None  # miss survives the round-trip

    def test_old_cache_version_ignored(self, monkeypatch, tmp_path):
        path = tmp_path / "location_cache.json"
        monkeypatch.setenv("LOCATION_CACHE_PATH", str(path))
        invalid = ({"legacy": None}, {"version": 1, "places": {"stale": None}},
                   {"version": 2, "places": []})
        for envelope in invalid:
            locations._LOCATION_CACHE.clear()
            path.write_text(json.dumps(envelope), encoding="utf-8")
            locations.load_location_cache()
            assert locations._LOCATION_CACHE == {}

        path.write_text(json.dumps({"version": 3, "places": {
            "miss": None,
            "graz": {"place": "Graz", "region": "Steiermark", "country": "Österreich",
                     "lat": 47.0707, "lon": 15.4395, "result_class": "place", "result_type": "city"},
        }}), encoding="utf-8")
        locations.load_location_cache()
        assert locations._LOCATION_CACHE["miss"] is None
        assert locations._LOCATION_CACHE["graz"]["coords"] == (47.0707, 15.4395)

    def test_cache_upgrade_keeps_verified_hits_but_retries_legacy_misses(self, monkeypatch, tmp_path):
        path = tmp_path / "cache.json"
        monkeypatch.setenv("LOCATION_CACHE_PATH", str(path))
        path.write_text(json.dumps({"version": 2, "places": {
            "bolzano": None, "graz": {"place": "Graz", "region": "Steiermark", "country": "Österreich",
                                    "lat": 47.07, "lon": 15.43, "result_class": "place", "result_type": "city"},
        }}))
        locations.load_location_cache()
        assert "bolzano" not in locations._LOCATION_CACHE
        assert locations._LOCATION_CACHE["graz"]["place"] == "Graz"

    def test_bolzano_county_matches_own_name_without_inventing_city(self, monkeypatch, tmp_path):
        payload = [{"lat": "46.6559296", "lon": "11.2301833", "class": "boundary",
                    "type": "administrative", "name": "Bozen", "address": {
                        "county": "Bozen", "ISO3166-2-lvl6": "IT-BZ", "state": "Trentino-Südtirol",
                        "country": "Italien", "country_code": "it"}}]
        monkeypatch.setattr(locations.requests, "get", lambda *a, **k: type(
            "Response", (), {"status_code": 200, "json": lambda self: payload})())
        record = locations._geocode_address_query("Bolzano")
        assert locations._record_matches_query("Bolzano", record)
        assert not locations._record_matches_query("Rome", record)
        assert record["place"] == "—"
        assert record["region"] == "Südtirol"
        monkeypatch.setenv("LOCATION_CACHE_PATH", str(tmp_path / "cache.json"))
        locations._LOCATION_CACHE["bolzano"] = record
        locations.save_location_cache()
        locations._LOCATION_CACHE.clear()
        locations.load_location_cache()
        assert locations._record_matches_query("Bolzano", locations._LOCATION_CACHE["bolzano"])

    def test_greater_sankt_polten_resolves_verified_own_city_not_negative_area_cache(self, monkeypatch):
        locations._LOCATION_CACHE["greater sankt polten"] = None
        locations._LOCATION_CACHE["sankt polten"] = None
        record = dict(place="St. Pölten", region="Niederösterreich", country="Österreich",
                      coords=(48.2043985, 15.6229118), result_class="boundary", result_type="administrative")
        locations._LOCATION_CACHE["st. pölten"] = record
        assert locations.normalize_location("Greater Sankt Polten")["place"] == "St. Pölten"
        assert locations.normalize_location("Greater Sankt Polten Area")["place"] == "St. Pölten"
        assert locations.clean_location_parts("Greater Berlin") == ["Berlin"]

    def test_english_zurich_reuses_verified_local_cache_over_negative_alias(self, monkeypatch):
        coords = (47.3744489, 8.5410422)
        locations._LOCATION_CACHE.update({
            "zurich": None,
            "zürich": dict(place="Zürich", region="Zürich", country="Schweiz", coords=coords,
                           result_class="boundary", result_type="administrative"),
            "switzerland": dict(place="—", region="—", country="Schweiz", coords=(46.8, 8.2),
                                result_class="boundary", result_type="administrative"),
        })
        monkeypatch.setattr(locations, "_geocode_lookup", lambda *a, **k: pytest.fail("unexpected lookup"))
        result = locations.normalize_location("Zurich, Zurich, Switzerland")
        assert result["display"] == "Zürich, Zürich, Schweiz"
        assert result["coords"] == coords

    def test_frankfurt_reuses_verified_main_cache_over_negative_short_name(self, monkeypatch):
        coords = (50.1106444, 8.6820917)
        locations._LOCATION_CACHE.update({
            "frankfurt": None,
            "frankfurt am main": dict(
                place="Frankfurt am Main", region="Hessen", country="Deutschland",
                coords=coords, result_class="boundary", result_type="administrative"),
        })
        monkeypatch.setattr(locations, "_geocode_lookup", lambda *a, **k: pytest.fail("unexpected lookup"))
        result = locations.normalize_location("Frankfurt")
        assert result["display"] == "Frankfurt am Main, Hessen, Deutschland"
        assert result["coords"] == coords

    def test_frankfurt_short_name_accepts_verified_nominatim_response(self, monkeypatch):
        calls = []
        payload = [{"lat": "50.1106444", "lon": "8.6820917", "class": "boundary",
                    "type": "administrative", "name": "Frankfurt am Main", "address": {
                        "city": "Frankfurt am Main", "state": "Hessen", "ISO3166-2-lvl4": "DE-HE",
                        "country": "Deutschland", "country_code": "de"}}]

        def fetch(*args, **kwargs):
            calls.append(kwargs["params"]["q"])
            return type("Response", (), {"status_code": 200, "json": lambda self: payload})()

        monkeypatch.setattr(locations.requests, "get", fetch)
        result = locations.normalize_location("Frankfurt")
        assert calls == ["frankfurt am main"]
        assert result["display"] == "Frankfurt am Main, Hessen, Deutschland"
        assert result["coords"] == (50.1106444, 8.6820917)

    def test_explicit_frankfurt_oder_is_not_rewritten_to_main(self, monkeypatch):
        record = dict(place="Frankfurt (Oder)", region="Brandenburg", country="Deutschland",
                      coords=(52.341, 14.551), result_class="boundary", result_type="administrative")
        locations._LOCATION_CACHE["frankfurt (oder)"] = record
        monkeypatch.setattr(locations, "_geocode_lookup", lambda *a, **k: pytest.fail("unexpected lookup"))
        assert locations._geocode_address("Frankfurt (Oder)") == record
        assert not locations._record_matches_query("Frankfurt", record)

    def test_frankfurt_alias_does_not_invent_a_location_on_geocoder_miss(self, monkeypatch):
        monkeypatch.setattr(locations, "_geocode_lookup", lambda *a, **k: None)
        assert locations.normalize_location("Frankfurt")["display"] == "—, —, —"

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

    def test_non_dach_place_classified_out_of_geo(self, monkeypatch):
        requests_seen = []

        def get(*args, **kwargs):
            params = kwargs["params"]
            requests_seen.append(params)
            if "countrycodes" in params:
                return _FakeResp(200, [])
            return _FakeResp(200, [{
                "lat": "51.5072", "lon": "-0.1276", "class": "place", "type": "city",
                "address": {"city": "London", "state": "England", "country": "Vereinigtes Königreich"},
            }])

        monkeypatch.setattr(locations.requests, "get", get)
        result = locations.normalize_location("London, England, Vereinigtes Königreich")

        assert result["place"] == locations.PLACEHOLDER
        assert result["region"] == locations.PLACEHOLDER
        assert result["country"] == "Vereinigtes Königreich"
        assert result["coords"] is None
        assert rank_jobs._row_out_of_geo(result) is True
        assert len(requests_seen) == 4
        assert "countrycodes" not in requests_seen[-1]

    @pytest.mark.parametrize("city,code,state", [
        ("Austin", "TX", "Texas"), ("San Francisco", "CA", "California"),
        ("Boston", "MA", "Massachusetts"), ("Seattle", "WA", "Washington"),
        ("New York", "NY", "New York"), ("Miami", "FL", "Florida"),
    ])
    def test_us_state_abbreviation_out_of_geo(self, monkeypatch, city, code, state):
        def get(*args, **kwargs):
            params = kwargs["params"]
            if "countrycodes" in params:
                return _FakeResp(200, [])
            return _FakeResp(200, [{
                "lat": "30.2672", "lon": "-97.7431", "class": "place", "type": "city",
                "address": {"city": city, "state": state, "country": "Vereinigte Staaten"},
            }])

        monkeypatch.setattr(locations.requests, "get", get)
        result = locations.normalize_location(f"{city}, {code}, USA")
        assert result["country"] == "Vereinigte Staaten"
        assert result["place"] == result["region"] == locations.PLACEHOLDER
        assert result["coords"] is None
        assert rank_jobs._row_out_of_geo(result) is True

    def test_localized_us_response_and_classification_cache(self, monkeypatch, tmp_path):
        calls = []

        def get(*args, **kwargs):
            calls.append(kwargs["params"])
            return _FakeResp(200, [] if "countrycodes" in kwargs["params"] else [{
                "lat": "37.77", "lon": "-122.42", "class": "boundary", "type": "administrative",
                "address": {"city": "San Francisco", "state": "Kalifornien",
                            "country": "Vereinigte Staaten von Amerika", "country_code": "us",
                            "ISO3166-2-lvl4": "US-CA"},
            }])

        monkeypatch.setattr(locations.requests, "get", get)
        result = locations.normalize_location("San Francisco, CA, USA")
        assert result["country"] == "Vereinigte Staaten von Amerika"
        assert result["place"] == result["region"] == "—"
        assert result["coords"] is None
        assert rank_jobs._row_out_of_geo(result)
        monkeypatch.setenv("LOCATION_CACHE_PATH", str(tmp_path / "locations.json"))
        locations.save_location_cache()
        locations._LOCATION_CACHE.clear()
        locations.load_location_cache()
        count = len(calls)
        assert locations.normalize_location("San Francisco, CA, USA") == result
        assert len(calls) == count

    @pytest.mark.parametrize("country,state_code", [
        ("Kanada", "US-CA"), ("—", "US-CA"), ("Schweiz", "US-CA"),
        ("Vereinigte Staaten von Amerika", "US-NY"),
    ])
    def test_localized_state_identifier_does_not_override_country_or_state(self, country, state_code):
        record = dict(place="San Francisco", region="Kalifornien", country=country,
                      state_code=state_code, coords=(37.77, -122.42),
                      result_class="boundary", result_type="administrative")
        assert not locations._record_matches_components(["San Francisco", "CA"], record)

    @pytest.mark.parametrize("country", ["Kanada", "—", "Schweiz"])
    def test_us_alias_requires_verified_us_country(self, country):
        record = dict(place="San Francisco", region="California", country=country,
                      coords=(37.77, -122.42), result_class="place", result_type="city")
        assert not locations._record_matches_components(["San Francisco", "CA"], record)

    def test_ca_is_not_a_country_or_city_alias(self):
        record = dict(place="Toronto", region="Ontario", country="Kanada",
                      coords=(43.65, -79.38), result_class="place", result_type="city")
        assert not locations._record_matches_components(["Toronto", "CA"], record)
        assert locations._record_matches_components(["Toronto", "Ontario", "Kanada"], record)
        assert not locations._record_matches_components(
            ["CA"], {**record, "place": "California", "country": "Vereinigte Staaten", "region": "—"})

    def test_ambiguous_dach_names_stay_in_dach(self, monkeypatch):
        responses = {
            "Linz": ("place", "city", {"city": "Linz", "state": "Oberösterreich", "country": "Österreich"}),
            "Bergheim": ("place", "town", {"town": "Bergheim", "state": "Nordrhein-Westfalen", "country": "Deutschland"}),
            "Thüringen": ("boundary", "administrative", {"state": "Thüringen", "country": "Deutschland"}),
        }
        calls = []

        def get(*args, **kwargs):
            query = kwargs["params"]["q"]
            calls.append(kwargs["params"])
            category, result_type, address = responses[query]
            return _FakeResp(200, [{
                "lat": "50", "lon": "10", "class": category, "type": result_type, "address": address,
            }])

        monkeypatch.setattr(locations.requests, "get", get)
        results = [locations.normalize_location(name) for name in responses]
        assert [result["country"] for result in results] == ["Österreich", "Deutschland", "Deutschland"]
        assert all(result["coords"] is not None for result in results)
        assert len(calls) == 3
        assert all("countrycodes" in params for params in calls)

    def test_country_check_counts_against_budget(self, monkeypatch):
        monkeypatch.setenv("LOCATION_GEOCODE_MAX", "2")
        calls = []

        def get(*args, **kwargs):
            calls.append(kwargs["params"])
            return _FakeResp(200, [])

        monkeypatch.setattr(locations.requests, "get", get)
        result = locations.normalize_location("Austin, TX")
        assert result == locations._placeholder_location()
        assert len(calls) == 2
        assert all("countrycodes" in params for params in calls)

    def test_country_classification_cache_revalidates_without_budget(self):
        record = {
            "place": "Austin", "region": "Texas", "country": "Vereinigte Staaten",
            "coords": (30.2672, -97.7431), "result_class": "place", "result_type": "city",
        }
        locations._LOCATION_CACHE["country-classification:austin tx"] = record

        assert locations._geocode_country_classification(["Austin", "TX"]) == record
        assert locations._loc_geocode_used == 0

    @pytest.mark.parametrize(
        "result_class, result_type, state",
        [("place", "city", "Oklahoma"), ("amenity", "restaurant", "Texas")],
    )
    def test_unmatched_country_classification_is_rejected(
        self, monkeypatch, result_class, result_type, state,
    ):
        def get(*args, **kwargs):
            params = kwargs["params"]
            if "countrycodes" in params:
                return _FakeResp(200, [])
            return _FakeResp(200, [{
                "lat": "30.2672", "lon": "-97.7431", "class": result_class, "type": result_type,
                "address": {"city": "Austin", "state": state, "country": "Vereinigte Staaten"},
            }])

        monkeypatch.setattr(locations.requests, "get", get)
        assert locations.normalize_location("Austin, TX") == locations._placeholder_location()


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

    def test_normalize_foreign_location_keeps_country_only(self, monkeypatch):
        requests_seen = []

        def get(*args, **kwargs):
            params = kwargs["params"]
            requests_seen.append(params)
            if "countrycodes" in params:
                return _FakeResp(200, [])
            return _FakeResp(200, [{
                "lat": "37.7749", "lon": "-122.4194", "class": "place", "type": "city",
                "address": {
                    "city": "San Francisco", "state": "California",
                    "country": "Vereinigte Staaten",
                },
            }])

        monkeypatch.setattr(locations.requests, "get", get)
        result = locations.normalize_location("San Francisco, California")

        assert result["place"] == locations.PLACEHOLDER
        assert result["region"] == locations.PLACEHOLDER
        assert result["country"] == "Vereinigte Staaten"
        assert result["coords"] is None
        assert locations._is_out_of_geo(result["country"], result["region"]) is True
        assert len(requests_seen) == 3
        assert "countrycodes" not in requests_seen[-1]

    def test_normalize_degrades_to_placeholder_when_nothing_resolves(self, monkeypatch):
        placeholder = {
            "place": locations.PLACEHOLDER, "region": locations.PLACEHOLDER,
            "country": locations.PLACEHOLDER, "coords": None,
            "display": f"{locations.PLACEHOLDER}, {locations.PLACEHOLDER}, {locations.PLACEHOLDER}",
        }
        # Nothing resolves (resolver returns None) -> placeholder, never raises.
        monkeypatch.setattr(locations, "_geocode_address", lambda p: None)
        monkeypatch.setattr(locations, "_geocode_country_classification", lambda parts: None)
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
