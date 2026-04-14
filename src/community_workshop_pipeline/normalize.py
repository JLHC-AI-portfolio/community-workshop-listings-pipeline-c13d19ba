from __future__ import annotations

import re
from datetime import datetime
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from dateutil import parser as date_parser

from .config import DEFAULT_TIMEZONE
from .models import NormalizedWorkshop, RawWorkshopRecord, ValidationResult


def _slugify(value: str) -> str:
    compact = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return compact or "unknown"


def _canonical_title(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _split_time_range(time_text: str) -> tuple[str, str]:
    normalized = time_text.replace("–", "-").replace(" to ", "-")
    parts = [part.strip() for part in normalized.split("-") if part.strip()]
    if len(parts) != 2:
        raise ValueError(f"Expected a two-part time range, got: {time_text}")
    return parts[0], parts[1]


def _parse_datetimes(date_text: str, time_text: str) -> tuple[datetime, datetime]:
    start_text, end_text = _split_time_range(time_text)
    timezone = ZoneInfo(DEFAULT_TIMEZONE)
    start_at = date_parser.parse(f"{date_text} {start_text}")
    end_at = date_parser.parse(f"{date_text} {end_text}")
    return start_at.replace(tzinfo=timezone), end_at.replace(tzinfo=timezone)


def _split_location(location: str) -> tuple[str, str]:
    if "," in location:
        venue, city = [part.strip() for part in location.split(",", 1)]
        return venue, city
    return location.strip(), "Maple Bay"


def _normalize_delivery_mode(value: str) -> str:
    lowered = value.lower()
    if "hybrid" in lowered:
        return "hybrid"
    if "remote" in lowered:
        return "remote-friendly"
    if "outdoor" in lowered:
        return "outdoor"
    return "in-person"


def _normalize_availability(value: str) -> str:
    lowered = value.lower()
    if "waitlist" in lowered:
        return "waitlist"
    if "member" in lowered:
        return "restricted"
    if "spot" in lowered or "seat" in lowered:
        return "open"
    return "open"


def _record_completeness(record: RawWorkshopRecord) -> int:
    populated = [
        record.title,
        record.instructor,
        record.date_text,
        record.time_text,
        record.location,
        record.delivery_mode,
        record.price_text,
        record.seats_text,
        record.notes,
    ]
    return sum(1 for field in populated if field) + len(record.tags)


def _normalize_detail_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme in {"http", "https"} and parsed.hostname in {"127.0.0.1", "localhost"}:
        normalized = parsed.path or "/"
        if parsed.fragment:
            normalized = f"{normalized}#{parsed.fragment}"
        return normalized
    return value


def normalize_records(
    raw_records: list[RawWorkshopRecord],
) -> tuple[list[NormalizedWorkshop], list[dict[str, object]]]:
    grouped: dict[str, list[RawWorkshopRecord]] = {}
    for raw_record in raw_records:
        venue, _ = _split_location(raw_record.location)
        start_at, _ = _parse_datetimes(raw_record.date_text, raw_record.time_text)
        dedupe_key = f"{_canonical_title(raw_record.title)}|{start_at.date().isoformat()}|{_slugify(venue)}"
        grouped.setdefault(dedupe_key, []).append(raw_record)

    normalized_records: list[NormalizedWorkshop] = []
    merge_groups: list[dict[str, object]] = []
    for dedupe_key, candidates in sorted(grouped.items()):
        canonical = max(candidates, key=_record_completeness)
        start_at, end_at = _parse_datetimes(canonical.date_text, canonical.time_text)
        venue, city = _split_location(canonical.location)
        merged_tags = sorted({tag for record in candidates for tag in record.tags})
        source_slugs = sorted({record.source_slug for record in candidates})
        source_patterns = sorted({record.source_pattern for record in candidates})
        source_urls = sorted({_normalize_detail_url(record.detail_url) for record in candidates})
        source_event_ids = sorted({record.source_event_id for record in candidates})
        merge_reason = (
            "Merged on normalized title, local day, and venue after punctuation cleanup."
            if len(candidates) > 1
            else "Direct normalization without duplicate merge."
        )

        normalized_record = NormalizedWorkshop(
            record_id=f"workshop-{start_at.strftime('%Y%m%d')}-{_slugify(canonical.title)}",
            dedupe_key=dedupe_key,
            title=canonical.title.replace("Rain-Barrel", "Rain Barrel"),
            instructor=canonical.instructor,
            start_at=start_at.isoformat(),
            end_at=end_at.isoformat(),
            timezone=DEFAULT_TIMEZONE,
            venue=venue,
            city=city,
            delivery_mode=_normalize_delivery_mode(canonical.delivery_mode),
            price_text=canonical.price_text,
            availability=_normalize_availability(canonical.seats_text),
            tags=merged_tags,
            source_slugs=source_slugs,
            source_patterns=source_patterns,
            source_urls=source_urls,
            source_event_ids=source_event_ids,
            notes=canonical.notes,
            merge_reason=merge_reason,
            provenance=[
                {
                    "source_slug": record.source_slug,
                    "source_event_id": record.source_event_id,
                    "title": record.title,
                    "date_text": record.date_text,
                    "time_text": record.time_text,
                    "location": record.location,
                    "delivery_mode": record.delivery_mode,
                    "price_text": record.price_text,
                    "seats_text": record.seats_text,
                    "tags": record.tags,
                    "detail_url": _normalize_detail_url(record.detail_url),
                    "evidence_excerpt": record.evidence_excerpt,
                    "extraction_mode": record.extraction_mode,
                    "runtime_gap": record.metadata.get("runtime_gap", ""),
                }
                for record in candidates
            ],
        )
        normalized_records.append(normalized_record)
        merge_groups.append(
            {
                "dedupe_key": dedupe_key,
                "raw_records": candidates,
                "normalized_record": normalized_record,
            }
        )

    normalized_records.sort(key=lambda record: (record.start_at, record.title))
    merge_groups.sort(key=lambda group: group["normalized_record"].start_at)
    return normalized_records, merge_groups


def validate_records(
    raw_records: list[RawWorkshopRecord],
    normalized_records: list[NormalizedWorkshop],
) -> list[ValidationResult]:
    results: list[ValidationResult] = []
    source_slugs = {record.source_slug for record in raw_records}
    results.append(
        ValidationResult(
            name="source coverage",
            status="pass" if source_slugs == {"garden_board", "town_calendar", "makerspace_stream", "member_preview"} else "fail",
            detail=f"Observed sources: {', '.join(sorted(source_slugs))}",
        )
    )

    missing_fields = [
        record.record_id
        for record in normalized_records
        if not all([record.title, record.instructor, record.start_at, record.end_at, record.venue, record.source_slugs])
    ]
    results.append(
        ValidationResult(
            name="required fields",
            status="pass" if not missing_fields else "fail",
            detail="All normalized rows carry required fields." if not missing_fields else f"Missing fields on: {', '.join(missing_fields)}",
        )
    )

    invalid_ranges = [
        record.record_id
        for record in normalized_records
        if datetime.fromisoformat(record.end_at) <= datetime.fromisoformat(record.start_at)
    ]
    results.append(
        ValidationResult(
            name="time ranges",
            status="pass" if not invalid_ranges else "fail",
            detail="Every workshop ends after it starts." if not invalid_ranges else f"Invalid ranges: {', '.join(invalid_ranges)}",
        )
    )

    record_ids = [record.record_id for record in normalized_records]
    dedupe_keys = [record.dedupe_key for record in normalized_records]
    results.append(
        ValidationResult(
            name="unique exported ids",
            status="pass" if len(record_ids) == len(set(record_ids)) else "fail",
            detail="Record ids are unique after normalization.",
        )
    )
    results.append(
        ValidationResult(
            name="unique dedupe keys",
            status="pass" if len(dedupe_keys) == len(set(dedupe_keys)) else "fail",
            detail="Dedupe keys are unique after merging.",
        )
    )
    return results
