import re
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta

from .urls import valid_url

# One slot of the Onisep column, between two "|": a date or a range of dates, then optionally,
# in this order, the hours, "en virtuel", a remark in parentheses and a link after "voir".
# "le 26/01/2027 de 08h00 à 17h00, en virtuel (remarque) voir https://…" has them all.
SLOT = re.compile(
    r"(?:le (?P<on>\d{2}/\d{2}/\d{4})"
    r"|du (?P<start>\d{2}/\d{2}/\d{4}) au (?P<end>\d{2}/\d{2}/\d{4}))"
    r"(?: de (?P<opens>\d{2}h\d{2}) à (?P<closes>\d{2}h\d{2}))?"
    r"(?P<online>,? en virtuel)?"
    r"(?: \((?P<remark>.*)\))?"
    r"(?: voir (?P<url>\S+))?"
)
SLOT_SEPARATOR = " | "
REGISTRATION_WAIVED = re.compile(r"\bsans\b|\bpas d|\bnon\b|conseill|recommand|possib")
REMARK_SEPARATOR = " ; "


@dataclass(frozen=True)
class OpenHouse:
    start_date: date
    end_date: date
    start_time: time | None = None
    end_time: time | None = None
    url: str = ""
    online: bool = False
    needs_registration: bool = False
    remark: str = ""


def parse_open_houses(label: str) -> list[OpenHouse]:
    """Read Onisep's `journees_portes_ouvertes`, the slots of one day, and days in a row, making
    one open house. A slot that cannot be read, or ends before it starts, is left out on its own:
    one typo must not hold back the open houses of every school."""
    matches = (SLOT.fullmatch(slot.strip()) for slot in label.split(SLOT_SEPARATOR))
    open_houses = (_open_house(match) for match in matches if match)
    return _merge(
        [open_house for open_house in open_houses if open_house and _is_possible(open_house)]
    )


def _open_house(match):
    """`None` for a day or a time that only looks right, such as "31/02/2027" or "24h00"."""
    try:
        return OpenHouse(
            start_date=_date(match["on"] or match["start"]),
            end_date=_date(match["on"] or match["end"]),
            start_time=_time(match["opens"]),
            end_time=_time(match["closes"]),
            url=valid_url(match["url"]),
            online=bool(match["online"]),
            needs_registration=_needs_registration(match["remark"] or ""),
            remark=(match["remark"] or "").strip(),
        )
    except ValueError:
        return None


def _is_possible(open_house):
    """Ends after it starts, as `Event` requires."""
    return (open_house.end_date, open_house.end_time or time.max) >= (
        open_house.start_date,
        open_house.start_time or time.min,
    )


def _needs_registration(remark):
    """Registration is only required when the remark neither waives nor merely advises it."""
    remark = remark.lower()
    return "inscri" in remark and not REGISTRATION_WAIVED.search(remark)


def _merge(open_houses):
    """One open house per day, since the import finds it back by its first day."""
    merged = []
    for open_house in sorted(open_houses, key=_chronological):
        if merged and merged[-1].start_date == open_house.start_date:
            merged[-1] = _same_day(merged[-1], open_house)
        elif merged and _continues(merged[-1], open_house):
            merged[-1] = replace(merged[-1], end_date=open_house.end_date)
        else:
            merged.append(open_house)
    return merged


def _chronological(open_house):
    return open_house.start_date, open_house.start_time or time.min


def _same_day(first, second):
    """From the first opening to the last closing, without hours unless both slots give them."""
    both_have_hours = None not in (first.start_time, second.start_time)
    return replace(
        first,
        end_date=max(first.end_date, second.end_date),
        start_time=first.start_time if both_have_hours else None,
        end_time=max(first.end_time, second.end_time) if both_have_hours else None,
        url=first.url or second.url,
        online=first.online and second.online,
        needs_registration=first.needs_registration or second.needs_registration,
        remark=REMARK_SEPARATOR.join(filter(None, (first.remark, second.remark))),
    )


def _continues(previous, following):
    """The next day, and otherwise the very same open house."""
    return (
        following.start_date == previous.end_date + timedelta(days=1)
        and replace(following, start_date=previous.start_date, end_date=previous.end_date)
        == previous
    )


def _date(value):
    return datetime.strptime(value, "%d/%m/%Y").date()


def _time(value):
    return datetime.strptime(value, "%Hh%M").time() if value else None
