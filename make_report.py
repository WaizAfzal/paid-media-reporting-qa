"""Build a self-contained paid-media performance report from two daily exports."""
import argparse
import csv
import os
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile

from export_data import load_export, parse_count, parse_day, parse_money


@dataclass
class Totals:
    spend: Decimal = Decimal(0)
    leads: int = 0
    days: set = field(default_factory=set)
    rows: int = 0

    @property
    def cpl(self):
        return self.spend / self.leads if self.leads else None


def load_period(path, bounds):
    rows, issues = load_export(path)
    if issues:
        number, reason = issues[0]
        raise ValueError(f"{path.name}: {len(issues)} rejected record(s), starting at record {number}: {reason}")
    if not rows:
        raise ValueError(f"{path.name}: no records")
    totals = defaultdict(Totals)
    for record in rows:
        if not bounds[0] <= record.day <= bounds[1]:
            raise ValueError(f"{path.name}: {record.day} lies outside the declared window")
        group = totals[record.platform]
        group.spend += record.spend
        group.leads += record.leads
        group.days.add(record.day)
        group.rows += 1
    return dict(totals)


def verify_controls(path, periods):
    control = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != ["period", "platform", "spend_pkr", "platform_leads"]:
            raise ValueError("controls header must be period,platform,spend_pkr,platform_leads")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError("control row has wrong number of columns")
            key = (row["period"], row["platform"])
            if key in control:
                raise ValueError("duplicate platform/period control")
            control[key] = (parse_money(row["spend_pkr"]), parse_count(row["platform_leads"]))
    actual = {(period, name): (item.spend, item.leads)
              for period, groups in periods for name, item in groups.items()}
    if actual != control:
        raise ValueError("export totals differ from controls or a platform/period control is missing or extra")


def money(value):
    return "—" if value is None else f"{value:,.2f}"


def percent_change(old, new):
    if old is None or new is None or old == 0:
        return "—"
    change = (new / old - 1) * 100
    return f"{change:+.1f}%"


def date_label(window):
    return f"{window[0]:%d %b %Y} – {window[1]:%d %b %Y}"


def cell(value):
    return "<td>" + escape(str(value)) + "</td>"


def html_report(previous, current, old_window, new_window, title, demo, checked):
    n_days = (old_window[1] - old_window[0]).days + 1
    groups = sorted(previous.keys() | current.keys())
    channel_cards = []
    coverage = []
    for platform in groups:
        old, new = previous.get(platform), current.get(platform)
        cpl_old = old.cpl if old else None
        cpl_new = new.cpl if new else None
        values = [
            ("Spend (PKR)", money(old.spend if old else None), money(new.spend if new else None)),
            ("Platform-reported leads", str(old.leads) if old else "—", str(new.leads) if new else "—"),
            ("Cost per reported lead (PKR)", money(cpl_old), money(cpl_new)),
        ]
        body = "".join(f'<tr><th scope="row">{a}</th>{cell(b)}{cell(c)}</tr>' for a, b, c in values)
        change = percent_change(cpl_old, cpl_new)
        channel_cards.append(f'<section class="channel"><div class="strap">Channel performance</div><h2>{platform}</h2>'
            f'<p class="stat">{money(cpl_new)} <span>PKR / reported lead</span></p><p class="change">Change in cost per lead &nbsp; <b>{change}</b></p>'
            f'<table><thead><tr><th>Metric</th><th>Previous</th><th>Current</th></tr></thead><tbody>{body}</tbody></table></section>')
        for label, group in [("Previous", old), ("Current", new)]:
            days, rows = (len(group.days), group.rows) if group else (0, 0)
            coverage.append(f'<tr><th scope="row">{platform}</th>{cell(label)}{cell(rows)}{cell(f"{days} / {n_days}")}'
                            f'{cell("Every date present" if days == n_days else "Confirm date gaps")}</tr>')
    prior_spend = sum(t.spend for t in previous.values())
    curr_spend = sum(t.spend for t in current.values())
    badge = "Synthetic portfolio example" if demo else "Agency reporting"
    status = ("Spend and platform lead totals match the supplied reference for each channel and period."
              if checked else "The report summarizes the input files. Independent platform totals were not supplied.")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} | Paid media report</title><style>
:root{{--ink:#102d31;--teal:#14684f;--muted:#415756;--line:#bfd0c8}}*{{box-sizing:border-box}}
body{{margin:0;background:#f2f5ef;color:var(--ink);font:16px/1.5 system-ui,Arial,sans-serif}}
main{{max-width:1020px;margin:0 auto;padding:36px 28px}}.strap,.badge{{font-size:.73rem;font-weight:750;letter-spacing:.12em;text-transform:uppercase}}
.badge{{color:#d0efe2}}header{{background:#143c3a;color:#fff;padding:30px 34px;border-radius:14px}}
h1{{font:normal clamp(2rem,5vw,3.7rem)/1.03 Georgia,serif;margin:9px 0 18px;letter-spacing:-.04em}}header p{{margin:5px 0}}
header small{{color:#def0e9}}.channels{{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin:20px 0}}
section{{background:#fff;padding:22px;border:1px solid var(--line);border-radius:12px}}h2{{font:normal 1.78rem Georgia,serif;margin:.22em 0 .4em}}
.strap,.change{{color:var(--teal)}}.stat{{font-size:1.9rem;font-weight:700;margin:0}}.stat span{{font-size:.84rem;color:var(--muted);font-weight:500}}
.change{{margin:0 0 16px}}table{{border-collapse:collapse;width:100%;font-size:.88rem}}th,td{{border-bottom:1px solid #dce5de;text-align:right;padding:7px 4px;font-variant-numeric:tabular-nums}}
th:first-child,td:first-child{{text-align:left}}thead th{{background:#edf3ed}}tbody th{{font-weight:500}}.scroll{{overflow-x:auto}}
.note{{max-width:85ch;color:var(--muted);font-size:.89rem}}footer{{margin:20px 0;color:var(--muted);font-size:.83rem}}
@media(max-width:720px){{main{{padding:14px}}header,section{{padding:18px}}.channels{{grid-template-columns:1fr}}}}
@media print{{@page{{size:A4;margin:12mm}}body{{background:white;font-size:11px}}main{{padding:0;max-width:none}}header{{color:#102d31;background:white;border-bottom:2px solid #14684f;padding:0 0 12px;border-radius:0}}header small,.badge{{color:#30554f}}.channels{{display:grid;grid-template-columns:1fr 1fr;gap:9px;margin:12px 0}}section{{padding:12px;break-inside:avoid}}h1{{font-size:2.2rem}}table{{font-size:10px}}.scroll{{overflow:visible}}.note{{font-size:10px}}}}
</style></head><body><main><header><div class="badge">{badge}</div><h1>{escape(title)}</h1>
<p><b>Current</b> &nbsp;{date_label(new_window)}<br><b>Previous</b> &nbsp;{date_label(old_window)}</p>
<p><small>Current spend &nbsp; PKR {money(curr_spend)} &nbsp; | &nbsp; Previous spend &nbsp; PKR {money(prior_spend)}</small></p></header>
<div class="channels">{''.join(channel_cards)}</div><section><div class="strap">Source checks</div><h2>Coverage and totals</h2>
<p class="note">{status}</p><div class="scroll"><table><thead><tr><th>Channel</th><th>Period</th><th>Campaign-day rows</th><th>Days present</th><th>Coverage</th></tr></thead><tbody>{''.join(coverage)}</tbody></table></div>
<p class="note">Cost per lead divides channel spend by the same platform’s reported leads. Platform counts can overlap across channels. A dash marks a missing observation or an undefined rate. A date present can still have missing campaigns. Confirm conversion definitions, attribution windows, reporting timezone and export filters with the account owner before interpreting changes.</p></section>
<footer>{'Fictional campaign data created for demonstration.' if demo else 'Prepared from the supplied daily campaign exports.'}</footer></main></body></html>"""


def generate(previous, current, old_window, new_window, output, title, demo=False, controls=None):
    days = (old_window[1] - old_window[0]).days
    if days < 0 or (new_window[1] - new_window[0]).days != days or new_window[0] <= old_window[1]:
        raise ValueError("use equal-length, nonoverlapping windows in chronological order")
    if output.suffix.lower() != ".html" or output.exists():
        raise ValueError("choose a new .html output path")
    old = load_period(previous, old_window)
    new = load_period(current, new_window)
    if controls:
        verify_controls(controls, [("previous", old), ("current", new)])
    html = html_report(old, new, old_window, new_window, title, demo, bool(controls))
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=output.parent, delete=False) as temp:
        tmp_path = Path(temp.name)
        try:
            temp.write(html)
            temp.flush()
        except BaseException:
            tmp_path.unlink(missing_ok=True)
            raise
    try:
        # Hard-link creation is atomic and refuses to replace a concurrent report.
        os.link(tmp_path, output)
    finally:
        tmp_path.unlink(missing_ok=True)
    return html


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("--previous-window", nargs=2, required=True, type=parse_day, metavar=("START", "END"))
    parser.add_argument("--current-window", nargs=2, required=True, type=parse_day, metavar=("START", "END"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--title", default="Paid media performance")
    parser.add_argument("--demo", action="store_true", help="label this as fictional portfolio data")
    parser.add_argument("--controls", type=Path, help="optional source-owner platform totals CSV")
    args = parser.parse_args()
    try:
        generate(args.previous, args.current, args.previous_window, args.current_window,
                 args.output, args.title, args.demo, args.controls)
    except (ValueError, OSError, csv.Error) as error:
        parser.exit(1, f"Report error: {error}\n")
    print(f"Created {args.output}")


if __name__ == "__main__":
    main()
