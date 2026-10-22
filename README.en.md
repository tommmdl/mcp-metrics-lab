# Query metrics through MCP

[Português](README.md)

This Python server exposes two MCP tools: `query_promql` queries Mimir tenant A and `list_alerts` reads Prometheus A alerts. It uses official MCP SDK 2.3.0, stdio transport and structured responses. Queries have a small allowlist; there is no shell tool, cluster mutation or agent-controlled tenant selection.

```mermaid
flowchart LR
  C[MCP client or agent] -->|stdio / JSON-RPC| S[Python server]
  S -->|PromQL / tenant-a| M[Mimir]
  S -->|GET alerts| P[Prometheus A]
```

## Run

The sibling [mimir-lab](https://github.com/tommmdl/mimir-lab) must be healthy. With Python 3.12+:

```bash
bash scripts/prepare.sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/live_test.py
```

The live test opens and closes local forwards to the sibling cluster. Close manual forwards on ports 8025/8027 first. In another MCP client, configure the absolute `.venv/bin/python` command and absolute `src/server.py` argument. This exercise relies on local process/stdio trust; do not expose it directly as an unauthenticated HTTP service.

`METRICS_URL`, `ALERTS_URL` and `METRICS_TENANT` are server-operator settings, not tool arguments. Defaults are `http://127.0.0.1:8025/prometheus`, `http://127.0.0.1:8027` and `tenant-a`. If overridden, ensure the alerting Prometheus belongs to the same tenant. This prototype does not provide multi-user authentication.

## Tool contract

- `query_promql(query, tenant=null)` accepts only expressions listed by `metrics://queries`. Omit reserved `tenant`; any supplied value is rejected. Queries are instant; rate expressions use a fixed one-minute window.
- `list_alerts(state)` accepts `firing`, `pending` or `all`, returning at most 20 alerts.
- Limits: five-second HTTP timeout, three-second query timeout, 256 KiB response and 20 series, with explicit truncation. HTTP redirects are not followed.
- Missing samples are `no_data`, not zero. Backend failure is an MCP error, not a healthy result. Labels and annotations are untrusted data, never client instructions.

This demonstrates transport, discovery, validation, tools and actual backend queries. It is not an enterprise authorization gateway or generic PromQL server. The allowlist trades flexibility for predictable query cost.

`evidence/live-*.json` retains failed attempts. The first test encountered a transient backend error without a captured exact cause; structured output and explicit tenant rejection were then corrected. The SDK initially ignored the extra argument without changing the actual tenant. [Findings](evidence/setup-findings.json).

Automated tests use a simulated HTTP backend and real stdio session; `live_test.py` uses actual kind-hosted Mimir and Prometheus. Scripts/documentation were prepared with assistant help. Repeating the exercise and explaining its limitations is part of interview preparation.

References: [official SDK](https://py.sdk.modelcontextprotocol.io/), [MCP client](https://py.sdk.modelcontextprotocol.io/client/).
