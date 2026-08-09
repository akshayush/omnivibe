"""UK property area advisor: personalised buy/sell suggestions from sample valuations."""

from __future__ import annotations

import csv
import math
import statistics
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

DATA_PATH = Path(__file__).resolve().parent / "data" / "property_valuation_sample.csv"

PRIORITY_KEYS = (
    "schools",
    "commute",
    "green_space",
    "growth",
    "affordability",
    "low_crime",
    "transport",
    "energy_efficiency",
)

LIFE_STAGES = (
    "first_time_buyer",
    "upsizing_family",
    "downsizer",
    "investor",
    "relocating",
)

Intent = Literal["buy", "sell", "both"]
RiskTolerance = Literal["low", "medium", "high"]
Timeline = Literal["asap", "3_months", "6_months", "12_months", "exploring"]


def _f(value: str | None, default: float | None = None) -> float | None:
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _i(value: str | None, default: int | None = None) -> int | None:
    parsed = _f(value)
    if parsed is None:
        return default
    return int(round(parsed))


def _truthy(value: str | None) -> bool:
    return str(value or "").strip().lower() in {"true", "1", "yes", "y"}


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    return float(statistics.median(values))


def _mean(values: list[float]) -> float | None:
    if not values:
        return None
    return float(statistics.fmean(values))


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


@dataclass
class CustomerProfile:
    customer_name: str = "Customer"
    intent: Intent = "buy"
    life_stage: str = "relocating"
    budget_min: int | None = None
    budget_max: int | None = None
    bedrooms_min: int | None = None
    bedrooms_max: int | None = None
    property_types: list[str] = field(default_factory=list)
    preferred_regions: list[str] = field(default_factory=list)
    preferred_cities: list[str] = field(default_factory=list)
    priorities: list[str] = field(default_factory=list)
    max_station_walk_minutes: int | None = None
    max_london_commute_minutes: int | None = None
    garden_required: bool = False
    parking_required: bool = False
    household_size: int | None = None
    annual_income: int | None = None
    risk_tolerance: RiskTolerance = "medium"
    timeline: Timeline = "exploring"
    current_town: str | None = None
    current_property_type: str | None = None
    current_bedrooms: int | None = None
    notes: str | None = None


@dataclass
class AreaStats:
    town_city: str
    region: str
    country: str
    property_count: int
    median_value: float
    avg_value: float
    value_p25: float
    value_p75: float
    avg_price_per_sqm: float | None
    growth_12m: float | None
    growth_5y: float | None
    demand_index: float | None
    avg_days_on_market: float | None
    sale_to_asking_pct: float | None
    school_quality: float | None
    crime_rate: float | None
    green_space_pct: float | None
    transport_score: float | None
    desirability: float | None
    avg_household_income: float | None
    employment_rate: float | None
    station_walk_minutes: float | None
    london_commute_minutes: float | None
    flood_high_share: float
    planning_risk: float | None
    epc_good_share: float
    garden_share: float
    parking_share: float
    property_types: dict[str, int]
    bedroom_counts: dict[int, int]
    sample_postcodes: list[str]
    wards: list[str]


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    rank = (len(sorted_vals) - 1) * pct
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return sorted_vals[low]
    weight = rank - low
    return sorted_vals[low] * (1 - weight) + sorted_vals[high] * weight


@lru_cache(maxsize=1)
def load_properties() -> tuple[dict[str, Any], ...]:
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Property sample data missing at {DATA_PATH}")

    rows: list[dict[str, Any]] = []
    with DATA_PATH.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        for raw in reader:
            value = _f(raw.get("estimated_property_value"))
            if value is None:
                continue
            rows.append(
                {
                    "property_id": raw.get("property_id") or "",
                    "property_type": (raw.get("property_type") or "").strip(),
                    "town_city": (raw.get("town_city") or "").strip(),
                    "region": (raw.get("region") or "").strip(),
                    "country": (raw.get("country") or "").strip(),
                    "postcode": (raw.get("postcode") or "").strip(),
                    "postcode_district": (raw.get("postcode_district") or "").strip(),
                    "ward": (raw.get("ward") or "").strip(),
                    "bedrooms": _i(raw.get("number_of_bedrooms")),
                    "estimated_value": value,
                    "price_per_sqm": _f(raw.get("estimated_price_per_sqm")) or _f(raw.get("price_per_sqm")),
                    "growth_12m": _f(raw.get("local_price_growth_12m_pct")),
                    "growth_5y": _f(raw.get("local_price_growth_5y_pct")),
                    "demand_index": _f(raw.get("demand_index")),
                    "days_on_market": _f(raw.get("avg_days_on_market")),
                    "sale_to_asking": _f(raw.get("sale_to_asking_price_pct")),
                    "school_quality": _f(raw.get("school_quality_score")),
                    "crime_rate": _f(raw.get("crime_rate")),
                    "green_space": _f(raw.get("green_space_pct")),
                    "transport": _f(raw.get("transport_access_score")),
                    "desirability": _f(raw.get("neighbourhood_desirability_score")),
                    "income": _f(raw.get("avg_household_income")),
                    "employment": _f(raw.get("employment_rate")),
                    "station_walk": _f(raw.get("station_walk_minutes")),
                    "london_commute": _f(raw.get("london_commute_minutes")),
                    "flood_risk": (raw.get("flood_risk_level") or "").strip().lower(),
                    "planning_risk": _f(raw.get("planning_risk_score")),
                    "epc": (raw.get("epc_rating") or "").strip().upper(),
                    "garden": _truthy(raw.get("garden_flag")),
                    "parking": (_i(raw.get("parking_spaces"), 0) or 0) > 0 or (_i(raw.get("garage_count"), 0) or 0) > 0,
                    "energy_cost": _f(raw.get("annual_energy_cost")),
                }
            )
    return tuple(rows)


@lru_cache(maxsize=1)
def load_area_stats() -> tuple[AreaStats, ...]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in load_properties():
        key = (row["town_city"], row["region"])
        if not key[0]:
            continue
        grouped.setdefault(key, []).append(row)

    areas: list[AreaStats] = []
    for (town, region), items in grouped.items():
        values = sorted(item["estimated_value"] for item in items)
        types: dict[str, int] = {}
        beds: dict[int, int] = {}
        for item in items:
            if item["property_type"]:
                types[item["property_type"]] = types.get(item["property_type"], 0) + 1
            if item["bedrooms"] is not None:
                beds[item["bedrooms"]] = beds.get(item["bedrooms"], 0) + 1

        postcodes = []
        for item in items:
            if item["postcode"] and item["postcode"] not in postcodes:
                postcodes.append(item["postcode"])
            if len(postcodes) >= 4:
                break

        wards = []
        for item in items:
            if item["ward"] and item["ward"] not in wards:
                wards.append(item["ward"])
            if len(wards) >= 3:
                break

        flood_high = sum(1 for item in items if item["flood_risk"] in {"high", "very high"})
        epc_good = sum(1 for item in items if item["epc"] in {"A", "B", "C"})

        areas.append(
            AreaStats(
                town_city=town,
                region=region,
                country=items[0]["country"] or "UK",
                property_count=len(items),
                median_value=float(_median(values) or 0),
                avg_value=float(_mean(values) or 0),
                value_p25=_percentile(values, 0.25),
                value_p75=_percentile(values, 0.75),
                avg_price_per_sqm=_mean([v for v in (item["price_per_sqm"] for item in items) if v is not None]),
                growth_12m=_mean([v for v in (item["growth_12m"] for item in items) if v is not None]),
                growth_5y=_mean([v for v in (item["growth_5y"] for item in items) if v is not None]),
                demand_index=_mean([v for v in (item["demand_index"] for item in items) if v is not None]),
                avg_days_on_market=_mean([v for v in (item["days_on_market"] for item in items) if v is not None]),
                sale_to_asking_pct=_mean([v for v in (item["sale_to_asking"] for item in items) if v is not None]),
                school_quality=_mean([v for v in (item["school_quality"] for item in items) if v is not None]),
                crime_rate=_mean([v for v in (item["crime_rate"] for item in items) if v is not None]),
                green_space_pct=_mean([v for v in (item["green_space"] for item in items) if v is not None]),
                transport_score=_mean([v for v in (item["transport"] for item in items) if v is not None]),
                desirability=_mean([v for v in (item["desirability"] for item in items) if v is not None]),
                avg_household_income=_mean([v for v in (item["income"] for item in items) if v is not None]),
                employment_rate=_mean([v for v in (item["employment"] for item in items) if v is not None]),
                station_walk_minutes=_mean([v for v in (item["station_walk"] for item in items) if v is not None]),
                london_commute_minutes=_mean([v for v in (item["london_commute"] for item in items) if v is not None]),
                flood_high_share=flood_high / len(items),
                planning_risk=_mean([v for v in (item["planning_risk"] for item in items) if v is not None]),
                epc_good_share=epc_good / len(items),
                garden_share=sum(1 for item in items if item["garden"]) / len(items),
                parking_share=sum(1 for item in items if item["parking"]) / len(items),
                property_types=dict(sorted(types.items(), key=lambda pair: (-pair[1], pair[0]))),
                bedroom_counts=dict(sorted(beds.items())),
                sample_postcodes=postcodes,
                wards=wards,
            )
        )

    return tuple(sorted(areas, key=lambda area: (-area.property_count, area.town_city)))


def get_form_options() -> dict[str, Any]:
    areas = load_area_stats()
    properties = load_properties()
    towns = sorted({area.town_city for area in areas})
    regions = sorted({area.region for area in areas if area.region})
    types = sorted({row["property_type"] for row in properties if row["property_type"]})
    values = [area.median_value for area in areas]
    return {
        "towns": towns,
        "regions": regions,
        "property_types": types,
        "priorities": list(PRIORITY_KEYS),
        "life_stages": list(LIFE_STAGES),
        "budget_bounds": {
            "min": int(min(values)) if values else 0,
            "max": int(max(values)) if values else 0,
            "median": int(_median(values) or 0),
        },
        "sample_size": len(properties),
        "area_count": len(areas),
    }


def _budget_window(profile: CustomerProfile) -> tuple[int | None, int | None]:
    low = profile.budget_min
    high = profile.budget_max

    if profile.annual_income and (low is None or high is None):
        # Rough UK affordability heuristic for demo personalisation.
        income_cap = int(profile.annual_income * 4.5)
        high = high if high is not None else income_cap
        low = low if low is not None else max(80_000, int(income_cap * 0.55))

    if profile.life_stage == "first_time_buyer" and high is None:
        high = 350_000
    if profile.life_stage == "downsizer" and low is None and high is None:
        low, high = 200_000, 550_000
    if profile.life_stage == "investor" and high is None:
        high = high or 450_000

    return low, high


def _bedroom_window(profile: CustomerProfile) -> tuple[int | None, int | None]:
    low = profile.bedrooms_min
    high = profile.bedrooms_max

    if profile.household_size and low is None:
        # Prefer enough bedrooms for the household, with light headroom.
        low = max(1, math.ceil(profile.household_size / 2))

    if profile.life_stage == "upsizing_family" and low is None:
        low = 3
    if profile.life_stage == "downsizer" and high is None:
        high = 3
    if profile.life_stage == "first_time_buyer" and high is None:
        high = 3

    return low, high


def _score_budget_fit(area: AreaStats, low: int | None, high: int | None) -> tuple[float, str | None]:
    if low is None and high is None:
        return 55.0, None

    target_low = low if low is not None else 0
    target_high = high if high is not None else 10_000_000
    overlap_low = max(area.value_p25, target_low)
    overlap_high = min(area.value_p75, target_high)

    if overlap_low <= overlap_high:
        span = max(area.value_p75 - area.value_p25, 1)
        coverage = (overlap_high - overlap_low) / span
        score = 70 + 30 * _clamp(coverage, 0, 1)
        return score, f"Typical values £{int(area.value_p25):,}–£{int(area.value_p75):,} sit inside the brief"

    # Distance penalty when band misses the area's interquartile range.
    if area.median_value < target_low:
        gap = (target_low - area.median_value) / max(target_low, 1)
        score = _clamp(55 - gap * 120)
        return score, "Prices run below the stated budget — useful for stretch or investment yield"
    gap = (area.median_value - target_high) / max(target_high, 1)
    score = _clamp(55 - gap * 140)
    return score, "Prices sit above the budget band — better as aspirational shortlist"


def _score_bedrooms(area: AreaStats, low: int | None, high: int | None) -> tuple[float, str | None]:
    if not area.bedroom_counts:
        return 50.0, None
    total = sum(area.bedroom_counts.values())
    if low is None and high is None:
        return 60.0, None

    matched = 0
    for beds, count in area.bedroom_counts.items():
        if low is not None and beds < low:
            continue
        if high is not None and beds > high:
            continue
        matched += count

    share = matched / total
    score = 35 + 65 * share
    if share <= 0:
        return 20.0, "Thin stock for the requested bedroom range"
    return score, f"{share:.0%} of sample homes match the bedroom brief"


def _score_property_types(area: AreaStats, wanted: list[str]) -> tuple[float, str | None]:
    if not wanted:
        return 60.0, None
    total = sum(area.property_types.values()) or 1
    matched = sum(area.property_types.get(item, 0) for item in wanted)
    share = matched / total
    if share <= 0:
        return 15.0, "Preferred property types are scarce here"
    top = max(wanted, key=lambda name: area.property_types.get(name, 0))
    return 40 + 60 * share, f"Strong {top.lower()} presence ({share:.0%} of sample)"


def _priority_score(area: AreaStats, profile: CustomerProfile) -> tuple[float, list[str]]:
    priorities = [item for item in profile.priorities if item in PRIORITY_KEYS]
    if not priorities:
        # Infer from life stage when the agent leaves priorities blank.
        defaults = {
            "first_time_buyer": ["affordability", "transport", "growth"],
            "upsizing_family": ["schools", "green_space", "low_crime"],
            "downsizer": ["transport", "low_crime", "energy_efficiency"],
            "investor": ["growth", "affordability", "demand"],
            "relocating": ["transport", "commute", "desirability"],
        }
        priorities = [item for item in defaults.get(profile.life_stage, ["transport", "growth"]) if item in PRIORITY_KEYS]
        if "demand" in priorities:
            priorities = [item if item != "demand" else "growth" for item in priorities]

    reasons: list[str] = []
    scores: list[float] = []

    for priority in priorities:
        if priority == "schools":
            value = area.school_quality or 50
            scores.append(value)
            reasons.append(f"School quality index {value:.0f}/100")
        elif priority == "commute":
            if area.london_commute_minutes is None:
                scores.append(50)
            else:
                # Lower commute minutes score higher for London-oriented briefs.
                value = _clamp(100 - (area.london_commute_minutes / 2.2))
                scores.append(value)
                reasons.append(f"Approx. London commute {area.london_commute_minutes:.0f} min")
        elif priority == "green_space":
            value = area.green_space_pct or 40
            scores.append(_clamp(value * 1.1))
            reasons.append(f"Green space around {value:.0f}%")
        elif priority == "growth":
            g12 = area.growth_12m or 0
            g5 = area.growth_5y or 0
            value = _clamp(50 + g12 * 8 + g5 * 1.2)
            scores.append(value)
            reasons.append(f"Local growth ~{g12:+.1f}% / 12m, {g5:+.1f}% / 5y")
        elif priority == "affordability":
            # Relative to national sample median.
            all_medians = [item.median_value for item in load_area_stats()]
            national = _median(all_medians) or area.median_value
            value = _clamp(100 - ((area.median_value - national) / national) * 80)
            scores.append(value)
            reasons.append(f"Median estimate £{int(area.median_value):,} vs sample median £{int(national):,}")
        elif priority == "low_crime":
            crime = area.crime_rate
            if crime is None:
                scores.append(55)
            else:
                value = _clamp(100 - crime)
                scores.append(value)
                reasons.append(f"Crime index {crime:.0f} (lower is better)")
        elif priority == "transport":
            value = area.transport_score or 50
            scores.append(value)
            reasons.append(f"Transport access {value:.0f}/100")
        elif priority == "energy_efficiency":
            value = area.epc_good_share * 100
            scores.append(value)
            reasons.append(f"{value:.0f}% of sample homes rated EPC A–C")

    if not scores:
        return 55.0, reasons
    return float(statistics.fmean(scores)), reasons


def _hard_filters(area: AreaStats, profile: CustomerProfile) -> list[str]:
    notes: list[str] = []
    if profile.preferred_regions and area.region not in profile.preferred_regions:
        notes.append("outside_preferred_region")
    if profile.preferred_cities and area.town_city not in profile.preferred_cities:
        notes.append("outside_preferred_city")
    if profile.max_station_walk_minutes is not None and area.station_walk_minutes is not None:
        if area.station_walk_minutes > profile.max_station_walk_minutes + 15:
            notes.append("station_walk_stretch")
    if profile.max_london_commute_minutes is not None and area.london_commute_minutes is not None:
        if area.london_commute_minutes > profile.max_london_commute_minutes + 25:
            notes.append("commute_stretch")
    if profile.risk_tolerance == "low" and area.flood_high_share > 0.25:
        notes.append("flood_risk")
    if profile.risk_tolerance == "low" and (area.planning_risk or 0) > 0.45:
        notes.append("planning_risk")
    return notes


def _sell_score(area: AreaStats, profile: CustomerProfile) -> tuple[float, list[str]]:
    reasons: list[str] = []
    demand = area.demand_index or 55
    days = area.avg_days_on_market
    liquidity = 70.0 if days is None else _clamp(100 - days * 0.9)
    asking = area.sale_to_asking_pct or 97
    asking_score = _clamp((asking - 90) * 6)
    growth = _clamp(50 + (area.growth_12m or 0) * 10)

    type_boost = 0.0
    if profile.current_property_type:
        share = area.property_types.get(profile.current_property_type, 0) / max(sum(area.property_types.values()), 1)
        type_boost = share * 25
        if share > 0.15:
            reasons.append(f"Active market for {profile.current_property_type.lower()} stock")

    if profile.current_town and profile.current_town == area.town_city:
        type_boost += 12
        reasons.append("Matches the customer's current town — useful for local pricing comps")

    if days is not None:
        reasons.append(f"Average days on market ~{days:.0f}")
    if area.demand_index is not None:
        reasons.append(f"Demand index {demand:.0f}")
    if area.sale_to_asking_pct is not None:
        reasons.append(f"Sales achieve ~{asking:.1f}% of asking")

    score = 0.35 * demand + 0.25 * liquidity + 0.2 * asking_score + 0.2 * growth + type_boost
    return _clamp(score), reasons


def _buy_score(area: AreaStats, profile: CustomerProfile) -> tuple[float, list[str], dict[str, float]]:
    low, high = _budget_window(profile)
    bed_low, bed_high = _bedroom_window(profile)
    reasons: list[str] = []

    budget_score, budget_reason = _score_budget_fit(area, low, high)
    bed_score, bed_reason = _score_bedrooms(area, bed_low, bed_high)
    type_score, type_reason = _score_property_types(area, profile.property_types)
    priority_score, priority_reasons = _priority_score(area, profile)

    amenity = 60.0
    if profile.garden_required:
        amenity = area.garden_share * 100
        reasons.append(f"Garden present on {area.garden_share:.0%} of sample homes")
    if profile.parking_required:
        amenity = (amenity + area.parking_share * 100) / 2 if profile.garden_required else area.parking_share * 100
        reasons.append(f"Parking available on {area.parking_share:.0%} of sample homes")

    if budget_reason:
        reasons.append(budget_reason)
    if bed_reason:
        reasons.append(bed_reason)
    if type_reason:
        reasons.append(type_reason)
    reasons.extend(priority_reasons[:3])

    components = {
        "budget": budget_score,
        "bedrooms": bed_score,
        "property_type": type_score,
        "priorities": priority_score,
        "amenities": amenity,
        "desirability": area.desirability or 55,
    }

    score = (
        0.28 * budget_score
        + 0.16 * bed_score
        + 0.12 * type_score
        + 0.28 * priority_score
        + 0.08 * amenity
        + 0.08 * (area.desirability or 55)
    )

    # Soft preference boosts
    if profile.preferred_cities and area.town_city in profile.preferred_cities:
        score += 8
        reasons.insert(0, "Preferred city for this customer")
    elif profile.preferred_regions and area.region in profile.preferred_regions:
        score += 5
        reasons.insert(0, "Inside the preferred region list")

    filters = _hard_filters(area, profile)
    if "flood_risk" in filters or "planning_risk" in filters:
        score -= 18
        reasons.append("Flagged for risk appetite — flood/planning elevated vs low-risk brief")
    if "commute_stretch" in filters or "station_walk_stretch" in filters:
        score -= 10
        reasons.append("Commute/station access stretches the stated limit")
    if profile.preferred_cities and area.town_city not in profile.preferred_cities:
        score -= 22
    if profile.preferred_regions and area.region not in profile.preferred_regions and not profile.preferred_cities:
        score -= 16

    return _clamp(score), reasons, components


def _personal_summary(profile: CustomerProfile, top_areas: list[dict[str, Any]]) -> str:
    name = profile.customer_name.strip() or "Your customer"
    intent = profile.intent
    stage = profile.life_stage.replace("_", " ")
    low, high = _budget_window(profile)
    budget_bit = ""
    if low is not None and high is not None:
        budget_bit = f" within £{low:,}–£{high:,}"
    elif high is not None:
        budget_bit = f" up to £{high:,}"
    elif low is not None:
        budget_bit = f" from £{low:,}"

    if not top_areas:
        return (
            f"For {name}, we could not form a confident shortlist from the sample book "
            f"with the current filters. Relax city/region locks or widen budget to continue."
        )

    lead = top_areas[0]
    second = top_areas[1]["town_city"] if len(top_areas) > 1 else None
    places = lead["town_city"] if not second else f"{lead['town_city']} and {second}"

    if intent == "sell":
        return (
            f"For {name} ({stage}), the sample market points to {places} as the strongest "
            f"selling environments for their brief — driven by demand, liquidity, and "
            f"achieved asking ratios. Use these as conversation anchors for pricing and timing."
        )
    if intent == "both":
        return (
            f"For {name} ({stage}), we balanced purchase fit{budget_bit} with sell-side heat. "
            f"Lead with {places}: buy-side match is personalised to household needs, while "
            f"sell signals show where stock like theirs clears faster."
        )
    return (
        f"For {name} ({stage}), the best buy shortlist{budget_bit} starts with {places}. "
        f"Scores weigh budget fit, bedroom stock, and the priorities captured in the brief — "
        f"not a generic UK league table."
    )


def _example_homes(area: AreaStats, profile: CustomerProfile, limit: int = 3) -> list[dict[str, Any]]:
    low, high = _budget_window(profile)
    bed_low, bed_high = _bedroom_window(profile)
    candidates = [
        row
        for row in load_properties()
        if row["town_city"] == area.town_city and row["region"] == area.region
    ]

    def rank(row: dict[str, Any]) -> tuple[int, float]:
        score = 0
        if profile.property_types and row["property_type"] in profile.property_types:
            score += 3
        if bed_low is not None and row["bedrooms"] is not None and row["bedrooms"] >= bed_low:
            score += 2
        if bed_high is not None and row["bedrooms"] is not None and row["bedrooms"] <= bed_high:
            score += 2
        if low is not None and row["estimated_value"] >= low:
            score += 1
        if high is not None and row["estimated_value"] <= high:
            score += 2
        if profile.garden_required and row["garden"]:
            score += 1
        if profile.parking_required and row["parking"]:
            score += 1
        # Prefer closer to mid-budget when available.
        mid = ((low or row["estimated_value"]) + (high or row["estimated_value"])) / 2
        distance = abs(row["estimated_value"] - mid)
        return (-score, distance)

    picked = sorted(candidates, key=rank)[:limit]
    return [
        {
            "property_id": row["property_id"],
            "property_type": row["property_type"],
            "bedrooms": row["bedrooms"],
            "postcode": row["postcode"],
            "estimated_value": int(row["estimated_value"]),
            "epc": row["epc"] or None,
            "garden": row["garden"],
            "parking": row["parking"],
        }
        for row in picked
    ]


def recommend_areas(profile: CustomerProfile, limit: int = 5, use_llm: bool = True) -> dict[str, Any]:
    areas = list(load_area_stats())
    ranked: list[dict[str, Any]] = []

    for area in areas:
        buy_score = 0.0
        sell_score = 0.0
        buy_reasons: list[str] = []
        sell_reasons: list[str] = []
        components: dict[str, float] = {}

        if profile.intent in {"buy", "both"}:
            buy_score, buy_reasons, components = _buy_score(area, profile)
        if profile.intent in {"sell", "both"}:
            sell_score, sell_reasons = _sell_score(area, profile)

        if profile.intent == "buy":
            total = buy_score
            action = "buy"
        elif profile.intent == "sell":
            total = sell_score
            action = "sell"
        else:
            total = 0.55 * buy_score + 0.45 * sell_score
            action = "buy_and_sell"

        # Skip tiny samples for cleaner demos unless preferred.
        if area.property_count < 8 and area.town_city not in profile.preferred_cities:
            total *= 0.85

        if total < 28 and profile.preferred_cities and area.town_city not in profile.preferred_cities:
            continue

        reasons = []
        if action == "sell":
            reasons = sell_reasons
        elif action == "buy":
            reasons = buy_reasons
        else:
            reasons = buy_reasons[:3] + sell_reasons[:2]

        # Deduplicate while preserving order
        seen: set[str] = set()
        unique_reasons = []
        for reason in reasons:
            if reason not in seen:
                seen.add(reason)
                unique_reasons.append(reason)

        ranked.append(
            {
                "town_city": area.town_city,
                "region": area.region,
                "country": area.country,
                "match_score": round(total, 1),
                "recommended_action": action,
                "headline": _area_headline(area, profile, action, total),
                "why_this_customer": unique_reasons[:5],
                "market": {
                    "median_estimated_value": int(area.median_value),
                    "value_range": [int(area.value_p25), int(area.value_p75)],
                    "growth_12m_pct": round(area.growth_12m, 2) if area.growth_12m is not None else None,
                    "growth_5y_pct": round(area.growth_5y, 2) if area.growth_5y is not None else None,
                    "demand_index": round(area.demand_index, 1) if area.demand_index is not None else None,
                    "avg_days_on_market": round(area.avg_days_on_market, 1) if area.avg_days_on_market is not None else None,
                    "school_quality_score": round(area.school_quality, 1) if area.school_quality is not None else None,
                    "transport_access_score": round(area.transport_score, 1) if area.transport_score is not None else None,
                    "green_space_pct": round(area.green_space_pct, 1) if area.green_space_pct is not None else None,
                    "crime_rate": round(area.crime_rate, 1) if area.crime_rate is not None else None,
                    "sample_properties": area.property_count,
                },
                "score_breakdown": {key: round(value, 1) for key, value in components.items()} if components else {
                    "sell_liquidity": round(sell_score, 1)
                },
                "sample_postcodes": area.sample_postcodes,
                "wards": area.wards,
                "example_homes": _example_homes(area, profile),
                "buy_score": round(buy_score, 1),
                "sell_score": round(sell_score, 1),
            }
        )

    ranked.sort(key=lambda item: (-item["match_score"], item["town_city"]))
    top = ranked[: max(1, min(limit, 8))]

    low, high = _budget_window(profile)
    bed_low, bed_high = _bedroom_window(profile)

    result: dict[str, Any] = {
        "customer": {
            "name": profile.customer_name.strip() or "Customer",
            "intent": profile.intent,
            "life_stage": profile.life_stage,
            "timeline": profile.timeline,
            "priorities": profile.priorities,
            "budget": {"min": low, "max": high},
            "bedrooms": {"min": bed_low, "max": bed_high},
            "property_types": profile.property_types,
            "preferred_regions": profile.preferred_regions,
            "preferred_cities": profile.preferred_cities,
            "notes": profile.notes,
        },
        "summary": _personal_summary(profile, top),
        "advisor_tips": _advisor_tips(profile, top),
        "recommendations": top,
        "meta": {
            "dataset_properties": len(load_properties()),
            "dataset_areas": len(load_area_stats()),
            "engine": "rule-based personalisation over UK property valuation sample",
            "llm_used": False,
            "llm_model": None,
        },
    }

    if use_llm:
        result = apply_llm_enrichment(result)
    return result


def apply_llm_enrichment(result: dict[str, Any]) -> dict[str, Any]:
    """Overlay OpenRouter copy onto scored recommendations when configured."""
    from backend.llm import enrich_property_brief, llm_configured

    if not llm_configured():
        return result

    enrichment = enrich_property_brief(result)
    if not enrichment:
        result["meta"]["llm_used"] = False
        result["meta"]["llm_error"] = "OpenRouter enrichment unavailable; showing rule-based brief."
        return result

    if enrichment.get("summary"):
        result["summary"] = enrichment["summary"]
    if enrichment.get("advisor_tips"):
        result["advisor_tips"] = enrichment["advisor_tips"]

    narratives = {
        str(item.get("town_city")): item
        for item in enrichment.get("area_narratives") or []
        if isinstance(item, dict) and item.get("town_city")
    }
    for area in result["recommendations"]:
        narrative = narratives.get(area["town_city"])
        if not narrative:
            continue
        headline = str(narrative.get("headline") or "").strip()
        reasons = narrative.get("why_this_customer")
        if headline:
            area["headline"] = headline
        if isinstance(reasons, list):
            cleaned = [str(reason).strip() for reason in reasons if str(reason).strip()]
            if cleaned:
                area["why_this_customer"] = cleaned[:5]

    result["meta"]["llm_used"] = True
    result["meta"]["llm_model"] = enrichment.get("model")
    result["meta"]["engine"] = (
        "rule-based area scoring + OpenRouter narrative personalisation"
    )
    return result


def _area_headline(area: AreaStats, profile: CustomerProfile, action: str, score: float) -> str:
    name = profile.customer_name.strip() or "this customer"
    if action == "sell":
        return f"Strong sell-side conditions in {area.town_city} for {name}"
    if action == "buy_and_sell":
        return f"{area.town_city}: balanced buy fit and sell liquidity for {name}"
    if score >= 75:
        return f"{area.town_city} is a high-confidence buy match for {name}"
    if score >= 60:
        return f"{area.town_city} deserves a shortlist conversation for {name}"
    return f"{area.town_city} is a secondary option if {name} widens the brief"


def _advisor_tips(profile: CustomerProfile, top: list[dict[str, Any]]) -> list[str]:
    tips: list[str] = []
    if profile.life_stage == "first_time_buyer":
        tips.append("Lead with deposit stretch and EPC running costs — first-time buyers feel monthly cashflow first.")
    if profile.life_stage == "upsizing_family":
        tips.append("Anchor the pitch on school quality and garden stock before price-per-sqm comparisons.")
    if profile.life_stage == "investor":
        tips.append("Compare 12-month growth with days-on-market so yield stories stay grounded in liquidity.")
    if profile.life_stage == "downsizer":
        tips.append("Emphasise transport access and lower-maintenance stock (flats/bungalows) over raw growth.")
    if profile.timeline == "asap":
        tips.append("Bias toward areas with higher demand and fewer average days on market for faster completion.")
    if profile.intent in {"sell", "both"} and top:
        leader = top[0]
        tips.append(
            f"For pricing talks, start from {leader['town_city']}'s sample median "
            f"(£{leader['market']['median_estimated_value']:,}) and recent asking achievement."
        )
    if profile.notes:
        tips.append("Customer notes were kept on the brief — reference them when presenting the shortlist.")
    if not tips:
        tips.append("Present the top two areas as a contrast: one lifestyle fit, one value/growth fit.")
    return tips[:4]
