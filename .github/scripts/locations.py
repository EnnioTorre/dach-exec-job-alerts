"""
Shared location primitives for the DACH job pipeline.

Foundation for a standardized `place, region, country` location: a raw-string
cleaner (strips UI/junk text and rejects filter/facet lists), a Haversine helper,
an out-of-geography predicate, and a Nominatim `addressdetails` resolver that
turns a place into its region/country/coords (German-market local form). All
region/country/coords come from geocoding, not a bundled table.
See .sdlc/tasks/locations-gazetteer-cleaner/spec.md and
.sdlc/tasks/geocode-addressdetails/spec.md.
"""

import json
import math
import os
import re
import time
import unicodedata

import requests
from scoring import GeocodeUnavailable

# Em dash used for unknown location parts. Never matched as a place.
PLACEHOLDER = "—"

# A location string with more comma-separated parts than this is treated as a
# filter/facet list (e.g. "all Austrian states") rather than a posting's own
# location, and rejected. The string-level half of PRD open-decision #9; the
# element-scoped half (read the posting's own location element) is Story 4.
MAX_LOCATION_PARTS = 5

# UI/navigation phrases that boards glue onto the location text (digest #109,
# e.g. "… CASuche erweitern"). Stripped as case-insensitive substrings. Kept to
# multi-word phrases so a real place name is never partially stripped.
_JUNK_PHRASES = (
    "suche erweitern",
    "mehr anzeigen",
    "alle jobs",
    "jobs anzeigen",
    "zur suche",
)

# In-geography countries (German-market local form). South Tyrol is in Italy but
# accepted via its region (see _is_out_of_geo).
_DACH_COUNTRIES = {"österreich", "deutschland", "schweiz"}
_SOUTH_TYROL_REGION = "südtirol"
_CITY_STATE_REGIONS = {
    ("wien", "österreich"): "Wien",
    ("berlin", "deutschland"): "Berlin",
    ("hamburg", "deutschland"): "Hamburg",
}
_NON_PLACE_TERMS = {
    "remote", "hybrid", "home office", "bundesweit",
    "europäische union", "eu", "eea", "emea", "dach",
}
_NON_PLACE_QUALIFIER = re.compile(
    r"\s*[\(\[]\s*(?:remote|hybrid|home[\s-]+office|bundesweit)\s*[\)\]]\s*$",
    re.IGNORECASE,
)
_CITY_NAME_ALIASES = {
    "frankfurt": "frankfurt am main",
    "vienna": "wien",
    "munich": "münchen",
    "zurich": "zürich",
    "sankt polten": "st. pölten",
    "sankt pölten": "st. pölten",
}
_NAME_ALIASES = {
    **_CITY_NAME_ALIASES,
    "germany": "deutschland",
    "austria": "österreich",
    "switzerland": "schweiz",
    "italy": "italien",
    "united kingdom": "vereinigtes königreich",
    "uk": "vereinigtes königreich",
    "great britain": "vereinigtes königreich",
    "united states": "vereinigte staaten",
    "vereinigte staaten von amerika": "vereinigte staaten",
    "united states of america": "vereinigte staaten",
    "usa": "vereinigte staaten",
    "us": "vereinigte staaten",
    "bolzano": "bozen",
}
_US_STATE_ALIASES = {
    "al": "alabama", "ak": "alaska", "az": "arizona", "ar": "arkansas",
    "ca": "california", "co": "colorado", "ct": "connecticut", "de": "delaware",
    "fl": "florida", "ga": "georgia", "hi": "hawaii", "id": "idaho",
    "il": "illinois", "in": "indiana", "ia": "iowa", "ks": "kansas",
    "ky": "kentucky", "la": "louisiana", "me": "maine", "md": "maryland",
    "ma": "massachusetts", "mi": "michigan", "mn": "minnesota", "ms": "mississippi",
    "mo": "missouri", "mt": "montana", "ne": "nebraska", "nv": "nevada",
    "nh": "new hampshire", "nj": "new jersey", "nm": "new mexico", "ny": "new york",
    "nc": "north carolina", "nd": "north dakota", "oh": "ohio", "ok": "oklahoma",
    "or": "oregon", "pa": "pennsylvania", "ri": "rhode island", "sc": "south carolina",
    "sd": "south dakota", "tn": "tennessee", "tx": "texas", "ut": "utah",
    "vt": "vermont", "va": "virginia", "wa": "washington", "wv": "west virginia",
    "wi": "wisconsin", "wy": "wyoming", "dc": "district of columbia",
}
_INHABITED_PLACE_TYPES = {
    "city", "town", "village", "municipality", "suburb",
    "hamlet", "isolated_dwelling", "quarter", "neighbourhood",
}

# Reference point for nearest-place selection in normalize_location.
_VIENNA = (48.2082, 16.3738)


def clean_location_parts(raw: str) -> list[str]:
    """
    Turn a raw scraped location string into candidate place strings.

    Strips UI/junk phrases, splits on commas, drops empty/whitespace-only parts,
    and rejects the whole string (returns []) when it has more than
    MAX_LOCATION_PARTS parts — a filter/facet list, not a posting's location.
    Never raises.
    """
    text = re.sub(r"^Greater\s+(.+?)(?:\s+Area)?$", r"\1", raw or "", flags=re.IGNORECASE)
    low = text.lower()
    for phrase in _JUNK_PHRASES:
        idx = low.find(phrase)
        while idx != -1:
            text = text[:idx] + text[idx + len(phrase):]
            low = text.lower()
            idx = low.find(phrase)

    metro = re.fullmatch(r"([A-ZÄÖÜ][\w]+(?:-[A-ZÄÖÜ][\w]+){2,})\s+[Aa]rea", text.strip())
    if metro:
        text = metro.group(1).replace("-", ",")
    else:
        text = re.sub(r"\s+(?:Metropolitan Area|Area|Region)$", "", text.strip(), flags=re.IGNORECASE)
    parts = [p.strip() for p in text.split(",")]
    parts = [p for p in parts if p]
    if len(parts) > MAX_LOCATION_PARTS:
        return []
    return parts


def _strip_non_place_qualifier(part: str) -> str | None:
    text = unicodedata.normalize("NFKC", part).strip()
    text = _NON_PLACE_QUALIFIER.sub("", text).strip(" \t,;-/–—()[]")
    if not text or _normalize_match_name(text) in _NON_PLACE_TERMS:
        return None
    return text


def _normalize_match_name(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).casefold()
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return " ".join(text.split())


def _match_name_alias(value: str) -> str:
    normalized = _normalize_match_name(value)
    return _normalize_match_name(_NAME_ALIASES.get(normalized, normalized))


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _is_out_of_geo(country: str, region: str | None = None) -> bool:
    """
    True when a location is outside the searched geography. In-geography when the
    country is Österreich/Deutschland/Schweiz, or the region is Südtirol (South
    Tyrol, in Italy, is accepted).
    """
    if (country or "").strip().lower() in _DACH_COUNTRIES:
        return False
    if (region or "").strip().lower() == _SOUTH_TYROL_REGION:
        return False
    return True


# --- Nominatim addressdetails resolver (region/country/coords per place) -------
# Same public endpoint and usage-policy discipline as scoring._geocode
# (ADR-0001), plus addressdetails=1 so the response carries address.state /
# address.country. Bounded per run, cached per place, and spaced >=1 req/s.
# Persistent failures raise; misses and skipped lookups remain unknown. Its
# budget/cache are independent of the ranker's (separate pipeline stages, processes).
_NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
_DEFAULT_GEOCODE_UA = (
    "dach-exec-job-alerts/1.0 (+https://github.com/EnnioTorre/dach-exec-job-alerts)"
)
_LOCATION_CACHE_VERSION = 3
_LOCATION_GEOCODE_MAX_ATTEMPTS = 3
_LOCATION_CACHE: dict[str, dict | None] = {}
_loc_geocode_used = 0
_last_loc_geocode_ts = 0.0


def _location_geocoding_enabled() -> bool:
    return os.getenv("RANK_GEOCODE", "true").strip().lower() not in {"0", "false", "no"}


def _location_geocode_budget() -> int:
    # Own budget knob so capping this stage never doubles the ranker's Nominatim
    # volume; falls back to RANK_GEOCODE_MAX, then 50. Non-numeric -> 50 (never raises).
    raw = os.getenv("LOCATION_GEOCODE_MAX") or os.getenv("RANK_GEOCODE_MAX") or "50"
    try:
        return int(raw)
    except ValueError:
        return 50


def _to_german_market(address: dict) -> tuple[str, str]:
    """
    Map a Nominatim `address` object (fetched with accept-language=de) to
    (region, country) in German-market local form. South Tyrol (in Italy) is
    normalised to region 'Südtirol' so _is_out_of_geo accepts it.
    """
    country = (address.get("country") or "").strip() or PLACEHOLDER
    region = (address.get("state") or address.get("region") or "").strip() or PLACEHOLDER
    is_italy = country.lower() in {"italien", "italy"} or (address.get("country_code") or "").lower() == "it"
    if is_italy:
        markers = " ".join(
            str(address.get(k, "")) for k in ("state", "county", "ISO3166-2-lvl4", "ISO3166-2-lvl6")
        ).lower()
        if any(m in markers for m in ("südtirol", "bolzano", "bozen", "it-bz")):
            region = "Südtirol"
            country = "Italien"
    return region, country


def _to_place(address: dict) -> str:
    """Settlement name from a Nominatim `address` (German via accept-language=de):
    first of city/town/village/municipality/suburb, else PLACEHOLDER. Never county/state."""
    for key in ("city", "town", "village", "municipality", "suburb"):
        val = (address.get(key) or "").strip()
        if val:
            return val
    return PLACEHOLDER


def _geocode_address_query(place: str, countrycodes: str | None = "at,de,ch,it") -> dict | None:
    """Make one Nominatim lookup; raise on outages or malformed successful responses."""
    params = {
        "q": place,
        "format": "json",
        "limit": 1,
        "addressdetails": 1,
        "accept-language": "de",
    }
    if countrycodes:
        params["countrycodes"] = countrycodes
    try:
        resp = requests.get(
            _NOMINATIM_URL,
            params=params,
            headers={"User-Agent": os.getenv("RANK_GEOCODE_USER_AGENT", _DEFAULT_GEOCODE_UA)},
            timeout=(3.05, 10),
        )
    except requests.RequestException as exc:
        raise GeocodeUnavailable(f"nominatim request failed for {place!r}: {exc}") from exc

    if resp.status_code == 429 or resp.status_code >= 500:
        raise GeocodeUnavailable(f"nominatim HTTP {resp.status_code} for {place!r}")
    if 400 <= resp.status_code < 500:
        return None
    if resp.status_code != 200:
        raise GeocodeUnavailable(f"nominatim unexpected HTTP {resp.status_code} for {place!r}")
    try:
        data = resp.json()
    except ValueError as exc:
        raise GeocodeUnavailable(f"nominatim invalid JSON for {place!r}: {exc}") from exc
    if not isinstance(data, list):
        raise GeocodeUnavailable(f"nominatim unexpected payload for {place!r}")
    if not data:
        return None
    try:
        top = data[0]
        if not isinstance(top, dict) or not isinstance(top.get("address"), dict):
            raise TypeError("result or address is not an object")
        address = top["address"]
        lat, lon = float(top["lat"]), float(top["lon"])
        if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("coordinates are out of range")
        region, country = _to_german_market(address)
        record = {
            "place": _to_place(address),
            "region": region,
            "country": country,
            "coords": (lat, lon),
            "result_class": top.get("class"),
            "result_type": top.get("type"),
        }
        if isinstance(address.get("ISO3166-2-lvl4"), str) and address["ISO3166-2-lvl4"]:
            record["state_code"] = address["ISO3166-2-lvl4"]
        if isinstance(top.get("name"), str) and top["name"]:
            record["verified_name"] = top["name"]
        return record
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise GeocodeUnavailable(f"nominatim malformed result for {place!r}: {exc}") from exc


def _record_matches_query(place: str, record: dict) -> bool:
    if not _record_matches_category(record):
        return False
    result_class = record.get("result_class")
    if result_class == "place":
        names = (record.get("place", ""),)
    else:
        names = (record.get("place", ""), record.get("region", ""), record.get("country", ""),
                 record.get("verified_name", ""))
    query = _match_name_alias(place)
    return any(name and name != PLACEHOLDER and _match_name_alias(name) == query for name in names)


def _record_matches_category(record: dict) -> bool:
    result_class = record.get("result_class")
    result_type = record.get("result_type")
    return (
        (result_class == "place" and result_type in _INHABITED_PLACE_TYPES)
        or (result_class == "boundary" and result_type == "administrative")
    )


def _record_matches_components(parts: list[str], record: dict) -> bool:
    if not parts or not _record_matches_category(record):
        return False
    fields = (
        record.get("place", ""),
        record.get("region", ""),
        record.get("country", ""),
    )
    used = set()
    for index, part in enumerate(parts):
        query = _match_name_alias(part)
        state_query = (
            _US_STATE_ALIASES.get(query, query)
            if _match_name_alias(record.get("country", "")) == "vereinigte staaten"
            else query
        )
        us_state = (
            query in _US_STATE_ALIASES
            and _match_name_alias(record.get("country", "")) == "vereinigte staaten"
            and str(record.get("state_code", "")).upper() == f"US-{query.upper()}"
        )
        candidates = range(3) if index == 0 else (1, 2)
        match = next(
            (
                field_index for field_index in candidates
                if field_index not in used
                and fields[field_index]
                and fields[field_index] != PLACEHOLDER
                and (field_index == 1 and us_state
                     or _match_name_alias(fields[field_index]) == (state_query if field_index == 1 else query))
            ),
            None,
        )
        if match is None:
            return False
        used.add(match)
    return True


def _geocode_lookup(place: str, countrycodes: str | None) -> dict | None:
    global _loc_geocode_used, _last_loc_geocode_ts
    if _loc_geocode_used >= _location_geocode_budget():
        return None

    _loc_geocode_used += 1
    last_exc = None
    for attempt in range(_LOCATION_GEOCODE_MAX_ATTEMPTS):
        elapsed = time.monotonic() - _last_loc_geocode_ts
        if elapsed < 1.0:
            time.sleep(1.0 - elapsed)
        _last_loc_geocode_ts = time.monotonic()
        try:
            return _geocode_address_query(place, countrycodes=countrycodes)
        except GeocodeUnavailable as exc:
            last_exc = exc
            print(f"  location geocode attempt {attempt + 1} failed for {place!r}: {exc}")

    raise GeocodeUnavailable(
        f"location geocoding unavailable for {place!r} "
        f"after {_LOCATION_GEOCODE_MAX_ATTEMPTS} attempts"
    ) from last_exc


def _geocode_address(place: str) -> dict | None:
    """
    Cached, budgeted, rate-limited addressdetails resolver. Returns
    {place, region, country, coords} or None when disabled, budget-exhausted, or
    the lookup is a legitimate miss. Raises GeocodeUnavailable on persistent failure.
    """
    key = (place or "").strip().lower()
    if not key:
        return None
    if key in _CITY_NAME_ALIASES:
        place = _CITY_NAME_ALIASES[key]
        key = place
    if key in _LOCATION_CACHE:
        cached = _LOCATION_CACHE[key]
        return cached if cached and _record_matches_query(place, cached) else None
    if not _location_geocoding_enabled():
        return None
    if _loc_geocode_used >= _location_geocode_budget():
        return None

    record = _geocode_lookup(place, countrycodes="at,de,ch,it")
    if record and not _record_matches_query(place, record):
        record = None
    _LOCATION_CACHE[key] = record
    return record


def _geocode_country_classification(parts: list[str]) -> dict | None:
    if not _location_geocoding_enabled():
        return None
    query = ", ".join(parts)
    key = f"country-classification:{_normalize_match_name(query)}"
    if key in _LOCATION_CACHE:
        cached = _LOCATION_CACHE[key]
        return cached if cached and _record_matches_components(parts, cached) else None
    if _loc_geocode_used >= _location_geocode_budget():
        return None

    record = _geocode_lookup(query, countrycodes=None)
    if record and not _record_matches_components(parts, record):
        record = None
    _LOCATION_CACHE[key] = record
    return record


def _location_cache_path() -> str:
    return os.getenv("LOCATION_CACHE_PATH", "/tmp/jobs/location_cache.json")


def load_location_cache() -> None:
    """Load a versioned per-place cache, ignoring legacy or malformed envelopes."""
    path = _location_cache_path()
    if not path:
        return
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        if (
            not isinstance(raw, dict)
            or type(raw.get("version")) is not int
            or raw["version"] not in (2, _LOCATION_CACHE_VERSION)
            or not isinstance(raw.get("places"), dict)
        ):
            return
        for k, v in raw["places"].items():
            if isinstance(v, dict) and "lat" in v and "lon" in v:
                _LOCATION_CACHE[k] = {
                    "place": v.get("place", PLACEHOLDER),
                    "region": v.get("region", PLACEHOLDER),
                    "country": v.get("country", PLACEHOLDER),
                    "coords": (float(v["lat"]), float(v["lon"])),
                    "result_class": v.get("result_class"),
                    "result_type": v.get("result_type"),
                }
                if v.get("state_code"):
                    _LOCATION_CACHE[k]["state_code"] = v["state_code"]
                if v.get("verified_name"):
                    _LOCATION_CACHE[k]["verified_name"] = v["verified_name"]
            elif raw["version"] == _LOCATION_CACHE_VERSION:
                _LOCATION_CACHE[k] = None
    except (OSError, json.JSONDecodeError, ValueError, TypeError, AttributeError):
        pass


def save_location_cache() -> None:
    """Persist a versioned per-place cache. Tolerates OSError; empty path is a no-op."""
    path = _location_cache_path()
    if not path:
        return
    try:
        serializable: dict[str, dict | None] = {}
        for k, v in _LOCATION_CACHE.items():
            if v:
                lat, lon = v["coords"]
                serializable[k] = {
                    "place": v.get("place", PLACEHOLDER),
                    "region": v["region"],
                    "country": v["country"],
                    "lat": lat,
                    "lon": lon,
                    "result_class": v.get("result_class"),
                    "result_type": v.get("result_type"),
                }
                if v.get("state_code"):
                    serializable[k]["state_code"] = v["state_code"]
                if v.get("verified_name"):
                    serializable[k]["verified_name"] = v["verified_name"]
            else:
                serializable[k] = None
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"version": _LOCATION_CACHE_VERSION, "places": serializable}, f)
    except OSError:
        pass


def _placeholder_location() -> dict:
    return {
        "place": PLACEHOLDER,
        "region": PLACEHOLDER,
        "country": PLACEHOLDER,
        "coords": None,
        "display": f"{PLACEHOLDER}, {PLACEHOLDER}, {PLACEHOLDER}",
    }


def _is_settlement(record: dict) -> bool:
    return bool((record.get("place") or "").strip()) and record.get("place") != PLACEHOLDER


def _has_hierarchical_context(resolved: list[tuple[str, dict]]) -> bool:
    for earlier_index, _, earlier in resolved:
        context = {
            value.strip().casefold()
            for value in (earlier.get("region", ""), earlier.get("country", ""))
            if value and value != PLACEHOLDER
        }
        for later_index, later_part, later in resolved:
            if later_index <= earlier_index:
                continue
            if later_part.strip().casefold() in context:
                return True
            if not _is_settlement(later):
                earlier_region = earlier.get("region", "").strip().casefold()
                later_region = later.get("region", "").strip().casefold()
                if (
                    earlier_region not in {"", PLACEHOLDER.casefold()}
                    and later_region not in {"", PLACEHOLDER.casefold()}
                ):
                    if earlier_region == later_region:
                        return True
                    continue
                earlier_country = earlier.get("country", "").strip().casefold()
                later_country = later.get("country", "").strip().casefold()
                if (
                    earlier_country not in {"", PLACEHOLDER.casefold()}
                    and earlier_country == later_country
                ):
                    return True
    return False


def normalize_location(raw: str) -> dict:
    """
    Turn a raw scraped location string into one standard structured location:
    {place, region, country, coords, display} in German-market local form, with
    PLACEHOLDER for unknown parts. Cleans + splits (clean_location_parts), resolves
    each candidate via _geocode_address, keeps the most-specific in-geography place
    for a hierarchical location, or the in-geography candidate closest to Vienna.
    When no in-geography result exists, it may retain a validated foreign country
    without its place or coordinates. Degrades to the placeholder when nothing
    resolves; persistent Nominatim failures raise GeocodeUnavailable (ADR-0002).
    """
    resolved = []
    for index, part in enumerate(clean_location_parts(raw)):
        query = _strip_non_place_qualifier(part)
        if query and (record := _geocode_address(query)):
            resolved.append((index, query, record))

    in_geo = [
        record for _, _, record in resolved
        if not _is_out_of_geo(record["country"], record["region"])
    ]
    if not in_geo:
        parts = [part for part in (_strip_non_place_qualifier(part) for part in clean_location_parts(raw)) if part]
        classification = _geocode_country_classification(parts) if parts else None
        if classification and _is_out_of_geo(classification["country"], classification["region"]):
            country = classification["country"]
            return {
                "place": PLACEHOLDER,
                "region": PLACEHOLDER,
                "country": country,
                "coords": None,
                "display": f"{PLACEHOLDER}, {PLACEHOLDER}, {country}",
            }
        return _placeholder_location()

    settlements = [record for record in in_geo if _is_settlement(record)]
    distinct_settlements = {record["place"].strip().casefold() for record in settlements}
    in_geo_resolved = [
        item for item in resolved
        if not _is_out_of_geo(item[2]["country"], item[2]["region"])
    ]
    if len(distinct_settlements) <= 1 and _has_hierarchical_context(in_geo_resolved):
        winner = settlements[0] if settlements else in_geo_resolved[0][2]
    else:
        pool = settlements or in_geo
        winner = min(
            pool,
            key=lambda r: _haversine_km(
                _VIENNA[0], _VIENNA[1], r["coords"][0], r["coords"][1]
            ),
        )

    place = winner.get("place", PLACEHOLDER)
    region = winner.get("region", PLACEHOLDER)
    country = winner.get("country", PLACEHOLDER)
    if region == PLACEHOLDER:
        region = _CITY_STATE_REGIONS.get((place.strip().casefold(), country.strip().casefold()), region)
    return {
        "place": place,
        "region": region,
        "country": country,
        "coords": winner["coords"],
        "display": f"{place}, {region}, {country}",
    }
