# SEO Traffic Drop Analysis, Recovery & Growth Auditor

<img src="assets/logo.png" width="120" alt="SEO Traffic & Recovery Auditor logo">

**Turn one Google Search Console export into an actionable SEO recovery and growth strategy.**

Developed by **Ahmad Mohee** · Version 1.0.4 · Python / MCP

[Product website](https://www.dbc21.com/p/seo-traffic-drop-analysis-recovery.html) · [Watch the Flight Arabia demonstration](https://www.youtube.com/watch?v=OUSsKK2z0t4) · [Support](https://www.dbc21.com/p/contact.html)

[![Watch the walkthrough](https://img.youtube.com/vi/OUSsKK2z0t4/hqdefault.jpg)](https://www.youtube.com/watch?v=OUSsKK2z0t4)

## Features

- Compare organic clicks, impressions, CTR and average position across two periods.
- Separate mathematical impression and CTR effects on click change (not causal attribution).
- Identify losses and gains by page, query, country, device and search appearance where available.
- Summarize website sections by hostname and first URL path segment.
- Discover peer-benchmark CTR scenarios and striking-distance ranking opportunities.
- Generate prioritized SEO actions, owners, suggested timeframes and KPIs.
- Compare dates with the public Google Search Status Dashboard in MCP mode.
- Optionally enrich landing pages with aligned Google / organic GA4 metrics.
- Export an original branded Excel workbook with an executive dashboard, instructions and data-quality warnings.

No paid SEO API, Google credentials or website administration access is needed.

## ChatGPT workflow

1. Open Google Search Console, select your property and navigate to Performance → Search results.
2. Select Date → Compare, using equivalent nonoverlapping periods (e.g. last 28 days versus previous period). Enable all four metrics and keep other filters consistent. Use English export headers and daily granularity when available.
3. Export → Download CSV. Keep the ZIP intact. Compatible Excel exports also work.
4. Select the configured ChatGPT plugin and attach the file. Ask for traffic analysis, recovery priorities, growth opportunities and the original Excel report.
5. Download the report before the link expires (60 minutes). Do not share the bearer link.

The Flight Arabia walkthrough demonstrates a six-month comparison. It is a demonstration of workflow, not a promise of similar results.

## Run locally without ChatGPT

Python 3.11+; Python 3.12 used in the Oracle deployment.

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell instead: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python cli.py sample_gsc_comparison.zip -o demo_audit.xlsx
```

Example output from the bundled synthetic dataset: 810 previous clicks, 410 current clicks, 400 lost clicks (49.38%), eight actions and nine growth opportunities. The CLI does not fetch Google update history. See [sample workbook](examples/sample_audit.xlsx) and [sample data](examples/samples/).

Optional GA4: export a landing-page CSV with Sessions, Key events and Total revenue where available; use the current GSC date range and Google / organic session-source/medium filter. Confirm the exact site origin, dates, currency and filter. Match is exact path plus query string, not search-query attribution.

```bash
python cli.py sample_gsc_comparison.zip --ga4 examples/samples/ga4.csv --origin https://example.com --confirm-ga4-aligned -o demo_ga4.xlsx
```

## MCP server

The server uses stateless Streamable HTTP, exposes `audit_seo_traffic`, and returns a temporary report URL. The hosted demonstration endpoint is `https://gpt.dbc21.com/traffic-seo/mcp`. Hosted availability and directory approval are separate from this source snapshot.

For a self-hosted instance, see [deployment notes](deploy/README.md). The included systemd unit is deliberately network-restricted for staging. Do not expose an unrestricted service or copy production credentials into this repository.

## Architecture

```mermaid
flowchart LR
    A[ChatGPT file reference] --> B[MCP server and rate guard]
    B --> C[Bounded audit subprocess]
    C --> D[Restricted HTTPS downloader]
    D --> E[GSC and optional GA4 parser]
    E --> F[Deterministic SEO analysis]
    F --> G[Excel report]
    G --> H[Expiring report URL]
```

| Module | Responsibility |
| --- | --- |
| `audit.py` | Parsing, comparisons, opportunities and actions |
| `report.py` | Excel formatting and report generation |
| `network.py` | Exact-host HTTPS downloads and Google status feed |
| `server.py` | MCP tool, report storage and download routes |
| `worker_runner.py` | Disposable subprocess and execution deadline |
| `rate_guard.py` | Global token-bucket request controls |
| `cli.py` | Offline audit workflow |

## Security and limitations

Inputs are untrusted; original uploads are processed in memory. Exact approved download hosts, public IPv4 validation and TLS hostname verification restrict outbound downloads. Redirects are rejected. One audit slot, a 90-second worker deadline, bounded input and report storage, rate limits and formula-injection mitigation are implemented. Report URLs are bearer capabilities, not account-bound access. See [SECURITY.md](SECURITY.md).

GSC exports can omit anonymized/truncated rows, and dimensions overlap. Do not sum losses across dimensions or infer query-to-page relationships. The tool does not crawl websites, verify indexing, establish algorithm-update causation or guarantee rankings. Peer CTR and striking-distance results are scenarios, not forecasts. Optional GA4 alignment is user-confirmed. Synthetic fixtures are not real customer data.

## Project links

[Privacy policy](https://www.dbc21.com/p/privacy.html) · [Terms of service](https://www.dbc21.com/p/terms-of-service.html) · [Support](mailto:ahmadmohee@gmail.com)

## License

Copyright Ahmad Mohee. No open-source license has been selected for this snapshot. Publication alone does not grant reuse or redistribution rights beyond applicable law and platform terms. Contact the author for licensing inquiries.
