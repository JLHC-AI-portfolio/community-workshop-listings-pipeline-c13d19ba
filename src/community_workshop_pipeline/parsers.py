from __future__ import annotations

from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .models import ParseNotice, RawWorkshopRecord


def _text(node) -> str:
    return node.get_text(" ", strip=True) if node else ""


def _strip_prefix(text: str, prefix: str) -> str:
    return text[len(prefix) :].strip() if text.startswith(prefix) else text.strip()


def _card_excerpt(card) -> str:
    return card.get_text(" ", strip=True)[:240]


def _build_skipped_notice(
    *,
    source_slug: str,
    source_name: str,
    event_id: str,
    missing_fields: list[str],
    card,
) -> ParseNotice:
    return ParseNotice(
        source_slug=source_slug,
        source_name=source_name,
        notice_type="skipped_row",
        location=event_id or "unknown-event",
        message=f"Skipped row because required fields were missing: {', '.join(missing_fields)}.",
        evidence_excerpt=_card_excerpt(card),
    )


def parse_static_listings(
    html: str,
    page_url: str,
    *,
    include_notices: bool = False,
) -> list[RawWorkshopRecord] | tuple[list[RawWorkshopRecord], list[ParseNotice]]:
    soup = BeautifulSoup(html, "html.parser")
    records: list[RawWorkshopRecord] = []
    notices: list[ParseNotice] = []
    for card in soup.select("section.workshop-card"):
        title = _text(card.select_one(".title"))
        date_text = _text(card.select_one(".date"))
        time_text = _text(card.select_one(".time"))
        location = _text(card.select_one(".location"))
        detail_link = card.select_one("a.details")
        missing_fields = [
            field_name
            for field_name, value in {
                "title": title,
                "date": date_text,
                "time": time_text,
                "location": location,
                "details link": detail_link["href"] if detail_link and detail_link.has_attr("href") else "",
            }.items()
            if not value
        ]
        if missing_fields:
            notices.append(
                _build_skipped_notice(
                    source_slug="garden_board",
                    source_name="Garden Board",
                    event_id=card.get("data-event-id", ""),
                    missing_fields=missing_fields,
                    card=card,
                )
            )
            continue
        detail_url = urljoin(page_url, detail_link["href"])
        records.append(
            RawWorkshopRecord(
                source_slug="garden_board",
                source_name="Garden Board",
                source_pattern="static_html",
                source_event_id=card.get("data-event-id", ""),
                title=title,
                instructor=_strip_prefix(_text(card.select_one(".host")), "with "),
                date_text=date_text,
                time_text=time_text,
                location=location,
                delivery_mode=_text(card.select_one(".format")),
                price_text=_text(card.select_one(".price")),
                seats_text=_text(card.select_one(".seats")),
                tags=[_text(tag) for tag in card.select(".tags li")],
                detail_url=detail_url,
                notes=_text(card.select_one(".notes")),
                evidence_excerpt=f"{title} | {date_text} | {time_text} | {location}",
            )
        )
    if include_notices:
        return records, notices
    return records


def parse_paginated_listings(
    html: str,
    page_url: str,
    *,
    include_notices: bool = False,
) -> tuple[list[RawWorkshopRecord], str | None] | tuple[list[RawWorkshopRecord], str | None, list[ParseNotice]]:
    soup = BeautifulSoup(html, "html.parser")
    records: list[RawWorkshopRecord] = []
    notices: list[ParseNotice] = []
    for card in soup.select("article.listing"):
        title = _text(card.select_one(".headline"))
        date_text = _text(card.select_one(".when"))
        time_text = _text(card.select_one(".slot"))
        location = _text(card.select_one(".where"))
        detail_link = card.select_one("a.details")
        missing_fields = [
            field_name
            for field_name, value in {
                "title": title,
                "date": date_text,
                "time": time_text,
                "location": location,
                "details link": detail_link["href"] if detail_link and detail_link.has_attr("href") else "",
            }.items()
            if not value
        ]
        if missing_fields:
            notices.append(
                _build_skipped_notice(
                    source_slug="town_calendar",
                    source_name="Town Calendar",
                    event_id=card.get("data-event-id", ""),
                    missing_fields=missing_fields,
                    card=card,
                )
            )
            continue
        detail_url = urljoin(page_url, detail_link["href"])
        records.append(
            RawWorkshopRecord(
                source_slug="town_calendar",
                source_name="Town Calendar",
                source_pattern="paginated_html",
                source_event_id=card.get("data-event-id", ""),
                title=title,
                instructor=_strip_prefix(_text(card.select_one(".presenter")), "Facilitator: "),
                date_text=date_text,
                time_text=time_text,
                location=location,
                delivery_mode=_text(card.select_one(".mode")),
                price_text=_text(card.select_one(".price")),
                seats_text=_text(card.select_one(".seats")),
                tags=[_text(tag) for tag in card.select(".topics span")],
                detail_url=detail_url,
                notes=_text(card.select_one(".notes")),
                evidence_excerpt=f"{title} | {date_text} | {time_text} | {location}",
            )
        )
    next_link = soup.select_one("a.next")
    next_url = urljoin(page_url, next_link["href"]) if next_link else None
    if include_notices:
        return records, next_url, notices
    return records, next_url


def parse_js_rendered_listings(
    html: str,
    page_url: str,
    extraction_mode: str,
    runtime_gap: str = "",
    *,
    include_notices: bool = False,
) -> list[RawWorkshopRecord] | tuple[list[RawWorkshopRecord], list[ParseNotice]]:
    soup = BeautifulSoup(html, "html.parser")
    records: list[RawWorkshopRecord] = []
    notices: list[ParseNotice] = []
    for card in soup.select("article.workshop-card"):
        title = _text(card.select_one(".title"))
        date_text = _text(card.select_one(".date"))
        time_text = _text(card.select_one(".time"))
        location = _text(card.select_one(".venue"))
        detail_link = card.select_one("a.details")
        missing_fields = [
            field_name
            for field_name, value in {
                "title": title,
                "date": date_text,
                "time": time_text,
                "location": location,
                "details link": detail_link["href"] if detail_link and detail_link.has_attr("href") else "",
            }.items()
            if not value
        ]
        if missing_fields:
            notices.append(
                _build_skipped_notice(
                    source_slug="makerspace_stream",
                    source_name="Makerspace Stream",
                    event_id=card.get("data-event-id", ""),
                    missing_fields=missing_fields,
                    card=card,
                )
            )
            continue
        detail_url = urljoin(page_url, detail_link["href"])
        metadata = {"runtime_gap": runtime_gap} if runtime_gap else {}
        records.append(
            RawWorkshopRecord(
                source_slug="makerspace_stream",
                source_name="Makerspace Stream",
                source_pattern="javascript_rendered",
                source_event_id=card.get("data-event-id", ""),
                title=title,
                instructor=_text(card.select_one(".presenter")),
                date_text=date_text,
                time_text=time_text,
                location=location,
                delivery_mode=_text(card.select_one(".mode")),
                price_text=_text(card.select_one(".price")),
                seats_text=_text(card.select_one(".seats")),
                tags=[_text(tag) for tag in card.select(".tags li")],
                detail_url=detail_url,
                notes=_text(card.select_one(".notes")),
                evidence_excerpt=f"{title} | {date_text} | {time_text} | {location}",
                extraction_mode=extraction_mode,
                metadata=metadata,
            )
        )
    if include_notices:
        return records, notices
    return records


def parse_session_listings(
    html: str,
    page_url: str,
    *,
    include_notices: bool = False,
) -> list[RawWorkshopRecord] | tuple[list[RawWorkshopRecord], list[ParseNotice]]:
    soup = BeautifulSoup(html, "html.parser")
    records: list[RawWorkshopRecord] = []
    notices: list[ParseNotice] = []
    for card in soup.select("section.workshop-card"):
        title = _text(card.select_one(".title"))
        date_text = _text(card.select_one(".date"))
        time_text = _text(card.select_one(".time"))
        location = _text(card.select_one(".location"))
        detail_link = card.select_one("a.details")
        missing_fields = [
            field_name
            for field_name, value in {
                "title": title,
                "date": date_text,
                "time": time_text,
                "location": location,
                "details link": detail_link["href"] if detail_link and detail_link.has_attr("href") else "",
            }.items()
            if not value
        ]
        if missing_fields:
            notices.append(
                _build_skipped_notice(
                    source_slug="member_preview",
                    source_name="Member Preview",
                    event_id=card.get("data-event-id", ""),
                    missing_fields=missing_fields,
                    card=card,
                )
            )
            continue
        detail_url = urljoin(page_url, detail_link["href"])
        records.append(
            RawWorkshopRecord(
                source_slug="member_preview",
                source_name="Member Preview",
                source_pattern="cookie_gated",
                source_event_id=card.get("data-event-id", ""),
                title=title,
                instructor=_strip_prefix(_text(card.select_one(".host")), "with "),
                date_text=date_text,
                time_text=time_text,
                location=location,
                delivery_mode=_text(card.select_one(".format")),
                price_text=_text(card.select_one(".price")),
                seats_text=_text(card.select_one(".seats")),
                tags=[_text(tag) for tag in card.select(".tags li")],
                detail_url=detail_url,
                notes=_text(card.select_one(".notes")),
                evidence_excerpt=f"{title} | {date_text} | {time_text} | {location}",
            )
        )
    if include_notices:
        return records, notices
    return records
