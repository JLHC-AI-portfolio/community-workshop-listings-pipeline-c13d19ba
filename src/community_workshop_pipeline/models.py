from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class RawWorkshopRecord:
    source_slug: str
    source_name: str
    source_pattern: str
    source_event_id: str
    title: str
    instructor: str
    date_text: str
    time_text: str
    location: str
    delivery_mode: str
    price_text: str
    seats_text: str
    tags: list[str]
    detail_url: str
    notes: str
    evidence_excerpt: str
    extraction_mode: str = "http"
    metadata: dict[str, str] = field(default_factory=dict)

    def to_item(self) -> dict[str, Any]:
        return {
            "source_slug": self.source_slug,
            "source_name": self.source_name,
            "source_pattern": self.source_pattern,
            "source_event_id": self.source_event_id,
            "title": self.title,
            "instructor": self.instructor,
            "date_text": self.date_text,
            "time_text": self.time_text,
            "location": self.location,
            "delivery_mode": self.delivery_mode,
            "price_text": self.price_text,
            "seats_text": self.seats_text,
            "tags": self.tags,
            "detail_url": self.detail_url,
            "notes": self.notes,
            "evidence_excerpt": self.evidence_excerpt,
            "extraction_mode": self.extraction_mode,
            "metadata": self.metadata,
        }

    @classmethod
    def from_item(cls, item: dict[str, Any]) -> "RawWorkshopRecord":
        return cls(
            source_slug=item["source_slug"],
            source_name=item["source_name"],
            source_pattern=item["source_pattern"],
            source_event_id=item["source_event_id"],
            title=item["title"],
            instructor=item["instructor"],
            date_text=item["date_text"],
            time_text=item["time_text"],
            location=item["location"],
            delivery_mode=item["delivery_mode"],
            price_text=item["price_text"],
            seats_text=item["seats_text"],
            tags=list(item.get("tags", [])),
            detail_url=item["detail_url"],
            notes=item.get("notes", ""),
            evidence_excerpt=item.get("evidence_excerpt", ""),
            extraction_mode=item.get("extraction_mode", "http"),
            metadata=dict(item.get("metadata", {})),
        )


@dataclass(slots=True)
class NormalizedWorkshop:
    record_id: str
    dedupe_key: str
    title: str
    instructor: str
    start_at: str
    end_at: str
    timezone: str
    venue: str
    city: str
    delivery_mode: str
    price_text: str
    availability: str
    tags: list[str]
    source_slugs: list[str]
    source_patterns: list[str]
    source_urls: list[str]
    source_event_ids: list[str]
    notes: str
    merge_reason: str
    provenance: list[dict[str, Any]]

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "record_id": self.record_id,
            "dedupe_key": self.dedupe_key,
            "title": self.title,
            "instructor": self.instructor,
            "start_at": self.start_at,
            "end_at": self.end_at,
            "timezone": self.timezone,
            "venue": self.venue,
            "city": self.city,
            "delivery_mode": self.delivery_mode,
            "price_text": self.price_text,
            "availability": self.availability,
            "tags": self.tags,
            "source_slugs": self.source_slugs,
            "source_patterns": self.source_patterns,
            "source_urls": self.source_urls,
            "source_event_ids": self.source_event_ids,
            "notes": self.notes,
            "merge_reason": self.merge_reason,
            "provenance": self.provenance,
        }

    def to_csv_row(self) -> dict[str, str]:
        return {
            "record_id": self.record_id,
            "dedupe_key": self.dedupe_key,
            "title": self.title,
            "instructor": self.instructor,
            "start_at": self.start_at,
            "end_at": self.end_at,
            "timezone": self.timezone,
            "venue": self.venue,
            "city": self.city,
            "delivery_mode": self.delivery_mode,
            "price_text": self.price_text,
            "availability": self.availability,
            "tags": "|".join(self.tags),
            "source_slugs": "|".join(self.source_slugs),
            "source_patterns": "|".join(self.source_patterns),
            "source_urls": "|".join(self.source_urls),
            "source_event_ids": "|".join(self.source_event_ids),
            "notes": self.notes,
            "merge_reason": self.merge_reason,
        }


@dataclass(slots=True)
class SourceRunSummary:
    source_slug: str
    source_name: str
    source_pattern: str
    raw_count: int
    final_count: int
    retry_count: int
    extraction_mode: str
    skipped_count: int = 0
    runtime_gap: str = ""


@dataclass(slots=True)
class ValidationResult:
    name: str
    status: str
    detail: str


@dataclass(slots=True)
class ParseNotice:
    source_slug: str
    source_name: str
    notice_type: str
    location: str
    message: str
    evidence_excerpt: str

    def to_dict(self) -> dict[str, str]:
        return {
            "source_slug": self.source_slug,
            "source_name": self.source_name,
            "notice_type": self.notice_type,
            "location": self.location,
            "message": self.message,
            "evidence_excerpt": self.evidence_excerpt,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "ParseNotice":
        return cls(
            source_slug=str(payload["source_slug"]),
            source_name=str(payload["source_name"]),
            notice_type=str(payload["notice_type"]),
            location=str(payload["location"]),
            message=str(payload["message"]),
            evidence_excerpt=str(payload["evidence_excerpt"]),
        )


@dataclass(slots=True)
class WorkflowResult:
    generated_at: str
    records: list[NormalizedWorkshop]
    source_summaries: list[SourceRunSummary]
    validations: list[ValidationResult]
    parse_notices: list[ParseNotice]
    report_path: str
    csv_path: str
    json_path: str
    runtime_gaps: list[str]
    example_trace: dict[str, Any]
