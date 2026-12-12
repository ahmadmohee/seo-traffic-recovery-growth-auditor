# Security policy

Report suspected vulnerabilities privately to ahmadmohee@gmail.com. Do not post signed attachment URLs, report tokens, private client exports or credentials in public issues. Include a minimal synthetic reproduction and the affected version.

The v1.0.4 snapshot includes an exact HTTPS hostname allowlist, validated public IPv4 addresses with pinned TLS connections, no redirects, input/expansion limits, subprocess timeout, one audit slot and process-wide request-rate limits. Reports have 256-bit random bearer tokens and a 60-minute expiry; cleanup runs periodically and on audit initiation. Expiry does not guarantee secure erasure or deletion from infrastructure backups. Keep report directories private and exclude them from backups.

The hosted MCP is unauthenticated. Global rate limits are not per-user quotas or DDoS protection. Implement authentication, network-level egress restrictions and appropriate monitoring before processing sensitive production data. Never broaden attachment host rules to arbitrary Azure storage domains. Verify newly observed exact hosts before authorization.

Known review items: MCP errors are currently returned as text rather than consistently marked protocol errors; tool annotations need a publication review; attachment regions beyond the observed host remain unverified. Do not treat this snapshot as a security certification.
