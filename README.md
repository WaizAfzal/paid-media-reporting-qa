# Paid media reporting & export QA

Two offline Python tools for a small agency reporting on Google Ads and Meta Ads. All included campaign data is fictional. The example represents one fictional account, one campaign per platform and two equal 28-day windows. Open **sample/Paid-Media-Sample.html** in a browser to view the client-facing deliverable. **sample/WhatsApp-Update.txt** is a companion message checked against the same fictional data.

## Run locally

Open a terminal in the repository root and use Python 3.10 or later. On Windows use `py -3` in place of `python3`. Standard-library modules handle all calculations and file processing. A browser displays the finished report. Work on a local disk that supports hard links, such as an NTFS or ext4 drive.

```sh
python3 -m unittest discover -s tests -v
python3 make_report.py sample/previous.csv sample/current.csv --previous-window 2026-10-01 2026-10-28 --current-window 2026-11-01 2026-11-28 --controls sample/controls.csv --demo --output build/example.html
python3 clean_export.py sample/messy.csv build/qa-run-1
```

Use a fresh destination for each run. The third command deliberately returns status 2 because the fixture has four records requiring review. The accepted rows and exceptions still appear in its output directory. To run a clean example, replace `sample/messy.csv` with `sample/current.csv` and use a new directory.

## Project 1 · Paid-media reporting

**Buyer problem.** An account manager needs to explain how the cost of a lead changed, check the figures against source exports and produce a readable handout before a client meeting.

**Workflow.** Agree on a single account, currency, attribution convention per platform, timezone and reporting cut-off. Request two disjoint equal-length windows in chronological order. Map daily campaign data into the schema below. Have the account owner export spend and lead totals directly from the platform summaries into the optional control file. Run the report and inspect coverage before handoff. For client data omit `--demo`, and pass `--title "Monthly paid media review"` or another agreed title.

**Deliverable.** The HTML contains source coverage, platform spend, platform-reported lead counts, weighted cost per reported lead and percentage change against the previous window. It works without a web server or connection. Print via the browser menu or select Save as PDF. Dashboard updates use a fresh export and a new report file.

**Example walkthrough.** Across the two windows, total spend rose from PKR 30,000 to PKR 32,400. Google Ads went from 60 to 90 attributed leads as spend rose from PKR 18,000 to 21,600, bringing cost per lead from PKR 300 to 240. Meta Ads went from 60 to 45 leads as spend fell from PKR 12,000 to 10,800, bringing cost per lead from PKR 200 to 240. Ask the account owner to compare downstream lead quality by source before proposing a budget change. These fictional figures demonstrate the calculation and do not represent customer results.

**Control reconciliation.** Optional UTF-8 CSV columns must appear in this order: `period,platform,spend_pkr,platform_leads`. Use `previous` or `current` and the canonical platform names shown below. Include every observed period/platform combination exactly once. The report halts if the values disagree. The sample controls and rows share a synthetic generator; real verification requires the independently obtained reference described above. The report signals whether controls were used.

## Project 2 · Export cleanup and exception handoff

**Buyer problem.** Repeated exports may include multiple versions of the same campaign/day record, platform naming inconsistencies and missing values. Guessing which record to keep can distort spend and cost per lead.

**Workflow.** Accept one account per input. The cleaner reads UTF-8 CSV with or without a byte-order mark, tolerates header case and surrounding spaces, maps a small set of header aliases, and returns canonical rows. It keeps every identifiable copy of a duplicate key in the exception set, even when one copy also has an invalid amount. It preserves leading zeros in campaign identifiers. To retain those zeros in a spreadsheet, import the campaign ID column as text.

**Deliverable.** The output directory contains `clean.csv`, `exceptions.csv` and `qa.json`. The exception log uses source CSV record numbers starting at 2 after the header. A field spanning multiple physical lines still counts as one record. The log contains reasons rather than full raw rows. Ask the source owner which rows or values are correct, update a copy of the input and rerun to a new directory. Treat `ready_for_reporting: false` as a stop signal. A partial clean file may appear valid if submitted alone. Before reporting, require a successful QA run on the complete corrected source and verify control totals against the platform.

**Example handoff.** The supplied messy export has six records. Two pass. Both copies of one duplicated key, one USD record and one row with a missing lead count require owner review. The zero-lead entry is valid and stays in the clean file.

### Shared input contract

Supply precisely these seven columns in any order. Native platform exports require mapping to this contract. For a Google Ads file, use the account currency, daily cost and a lead-only conversion selection. A generic Conversions total may include purchases or other actions. For a Meta file, confirm each Results row uses the intended lead event and export at daily campaign grain. Reject mixed result indicators or separate them before creating the canonical input. Retain the native files and document the event, window, timezone, account ID and status filters for both periods. Export integer conversion counts under the chosen lead definition. A blank lead count means unknown. Fractional attribution, refunds, other currencies, additional platforms and multi-account aggregation need a scoped adapter.

| Column | Meaning and accepted values |
| --- | --- |
| date | YYYY-MM-DD at the account's agreed reporting timezone. Header alias: day. |
| platform | Google Ads or Meta Ads. Google and Meta are also accepted, case-insensitive. Header alias: source. |
| campaign_id | Stable text identifier. The row key is date, platform and campaign_id. |
| campaign | Campaign name. Header alias: campaign_name. |
| currency | PKR, case-insensitive. |
| spend_pkr | Nonnegative amount with up to two decimal places. Properly quoted thousands separators are accepted. Header alias: amount_spent. |
| platform_leads | Nonnegative whole-number leads as reported by this platform. Header alias: leads. |

Campaign names and IDs beginning with formula-like characters are quarantined. Preserve safe original exports for corrections. The workflow does not join personal lead details. Empty denominators appear as a dash. Each platform's own attribution window must be consistent across comparison periods. Channel-level counts cannot establish unique leads, profitability or causation.

## Delivery and optional deployment

1. Work locally using a client-approved space. Keep each account in its own folder outside the portfolio repository. Preserve source copies and review cut-off, timezone, reporting filters and the definition of a lead with the account owner.
2. Verify the test suite, inspect QA and control totals, and give the client a brief walkthrough of the HTML and the exceptions procedure. Use the client’s approved private delivery route after receiving permission.
3. A recipient needs only the generated HTML and a browser. For a local preview of the synthetic example, run `python3 -m http.server 8000 --bind 127.0.0.1 --directory sample` from the project root and open `http://127.0.0.1:8000/Paid-Media-Sample.html`. Press Ctrl+C to stop. No domain, account, paid API or hosting plan is required.

## Release verification

The suite contains 22 tests covering reference totals, weighted cost per lead, control mismatches, missing dates, zero leads, window boundaries, duplicate handling, invalid values, unsafe labels, header mapping and existing output protection. The two sample reporting files each contain 56 campaign-day records. Recreate the synthetic CSVs with `python3 sample/build_sample.py`. The generator deliberately replaces only the named fixtures inside its own sample directory.

### Reproduced locally

On Python 3.12, all 22 original tests passed. The reporting command reproduced the supplied HTML after normalizing line endings. On the six-record messy export, the cleanup command accepted two records, quarantined four and returned exit status 2. The valid current-period export accepted all 56 records and returned status 0. These are measured runs on the included fictional fixtures.

The shared parser and row checks live in `export_data.py`. `clean_export.py` uses them to write the accepted records, exception log and summary. `make_report.py` applies the same checks before reconciling controls and generating the report. The fixture generator, demos and original test suite are included.
