# SEO Traffic Drop Analysis, Recovery & Growth Auditor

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

## Source publication status

The v1.0.4 source package is prepared; its import into this repository is pending. The hosted MCP demonstration endpoint is `https://gpt.dbc21.com/traffic-seo/mcp`. Hosted availability and directory approval are separate from this source snapshot.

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

## Security and limitations

GSC exports can omit anonymized/truncated rows, and dimensions overlap. Do not sum losses across dimensions or infer query-to-page relationships. The tool does not crawl websites, verify indexing, establish algorithm-update causation or guarantee rankings. Peer CTR and striking-distance results are scenarios, not forecasts. Optional GA4 alignment is user-confirmed.

## Project links

[Privacy policy](https://www.dbc21.com/p/privacy.html) · [Terms of service](https://www.dbc21.com/p/terms-of-service.html) · [Support](mailto:ahmadmohee@gmail.com)

## License

Copyright Ahmad Mohee. No open-source license has been selected for this snapshot. Publication alone does not grant reuse or redistribution rights beyond applicable law and platform terms. Contact the author for licensing inquiries.
