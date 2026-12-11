"""Regenerate the fictional fixtures from the published reference totals."""
import csv
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEADER = ["date", "platform", "campaign_id", "campaign", "currency", "spend_pkr", "platform_leads"]
CONTROL = {"previous": (10, [(18000, 60), (12000, 60)]), "current": (11, [(21600, 90), (10800, 45)])}


def share(total, day):
    base, extra = divmod(total, 28)
    return base + int(day <= extra)


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def main():
    controls = []
    for name, (month, amounts) in CONTROL.items():
        rows = []
        for (platform, cid, campaign), (spend, leads) in zip(
            [("Google Ads", "G01", "Local search"), ("Meta Ads", "M01", "Lead forms")], amounts
        ):
            controls.append([name, platform, spend, leads])
            for day in range(1, 29):
                rows.append([date(2026, month, day), platform, cid, campaign, "PKR",
                             share(spend, day), share(leads, day)])
        write_csv(HERE / (name + ".csv"), HEADER, rows)
    write_csv(HERE / "controls.csv", ["period", "platform", "spend_pkr", "platform_leads"], controls)
    write_csv(HERE / "messy.csv",
              ["Day", "Source", "Campaign ID", "Campaign Name", "Currency", "Amount Spent", "Leads"],
              [["2026-11-01", " google ", "0004", " Search ", "pkr", "1,200.50", "4"],
               ["2026-11-02", "Meta", "A25", "Form", "PKR", "1250", "2"],
               ["2026-11-02", "Meta Ads", "A25", "Form revised", "PKR", "1250", "2"],
               ["2026-11-03", "Meta", "A25", "Form", "USD", "1250", "3"],
               ["2026-11-04", "Meta", "A25", "Form", "PKR", "900", ""],
               ["2026-11-05", "Google", "0004", "Search", "PKR", "800", "0"]])


if __name__ == "__main__":
    main()
