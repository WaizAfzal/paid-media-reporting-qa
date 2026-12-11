"""A shared, explicit contract for daily PKR paid-media exports."""
import csv
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

FIELDS = ("date", "platform", "campaign_id", "campaign", "currency", "spend_pkr", "platform_leads")
ALIASES = {
    "day": "date", "source": "platform", "campaign_name": "campaign",
    "amount_spent": "spend_pkr", "leads": "platform_leads",
}
PLATFORMS = {"google": "Google Ads", "google ads": "Google Ads", "meta": "Meta Ads", "meta ads": "Meta Ads"}


@dataclass(frozen=True)
class Record:
    day: date
    platform: str
    campaign_id: str
    campaign: str
    spend: Decimal
    leads: int

    @property
    def key(self):
        return self.day, self.platform, self.campaign_id

    def as_csv(self):
        return [self.day.isoformat(), self.platform, self.campaign_id, self.campaign,
                "PKR", format(self.spend, ".2f"), self.leads]


def safe_label(value, field):
    if not value:
        raise ValueError(f"{field} is blank")
    if value[0] in "=+-@" or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError(f"{field} contains a control character or formula-like prefix")
    return value


def parse_day(value):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("date must have YYYY-MM-DD format")
    return date.fromisoformat(value)


def parse_money(value):
    if not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]{1,2})?", value):
        raise ValueError("spend_pkr must be a nonnegative amount with at most two decimal places")
    return Decimal(value.replace(",", ""))


def parse_count(value):
    if not re.fullmatch(r"[0-9]+", value):
        raise ValueError("platform_leads must be a nonnegative whole number")
    return int(value)


def normalize(values):
    data = dict(zip(FIELDS, values))
    if data["currency"].upper() != "PKR":
        raise ValueError("currency must be PKR")
    platform = PLATFORMS.get(data["platform"].lower())
    if not platform:
        raise ValueError("platform must identify Google Ads or Meta Ads")
    return Record(parse_day(data["date"]), platform,
                  safe_label(data["campaign_id"], "campaign_id"),
                  safe_label(data["campaign"], "campaign"),
                  parse_money(data["spend_pkr"]), parse_count(data["platform_leads"]))


def load_export(path):
    """Quarantine malformed rows and every identifiable duplicate campaign/day key."""
    parsed, errors, keys = [], {}, {}
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, None)
        if not header:
            raise ValueError("CSV has no header")
        names = [re.sub(r"\s+", "_", item.strip().lower()) for item in header]
        mapped = [ALIASES.get(item, item) for item in names]
        if sorted(mapped) != sorted(FIELDS):
            raise ValueError("header must map exactly once to each of: " + ", ".join(FIELDS))
        positions = [mapped.index(field) for field in FIELDS]
        key_positions = positions[:3]
        for row_no, row in enumerate(reader, 2):
            # A malformed trailing field does not erase an identifiable duplicate key.
            if len(row) > max(key_positions):
                day_text, platform_text, cid_text = (row[i].strip() for i in key_positions)
                try:
                    day = parse_day(day_text)
                    cid = safe_label(cid_text, "campaign_id")
                    platform = PLATFORMS.get(platform_text.lower())
                    if platform:
                        keys[row_no] = (day, platform, cid)
                except ValueError:
                    pass
            if len(row) != len(header):
                errors[row_no] = "column count differs from header"
                continue
            values = [row[i].strip() for i in positions]
            try:
                parsed.append((row_no, normalize(values)))
            except ValueError as error:
                errors[row_no] = str(error)
    counts = Counter(keys.values())
    for number, key in keys.items():
        if counts[key] > 1:
            errors[number] = "; ".join(filter(None, [errors.get(number), "duplicate date/platform/campaign_id"]))
    clean = [record for number, record in parsed if number not in errors]
    return sorted(clean, key=lambda record: record.key), sorted(errors.items())
