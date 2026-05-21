# LongMemEval _s (n=50 stratified, long haystacks) comparison — ingrain-llm-sidecar vs hermes-default

n = 50 stratified questions, same answerer (Claude Code Sonnet via `claude --print`), same scorer (bidirectional substring + Jaccard).

## Headline

| Lane | Mean | n |
|---|---:|---:|
| hermes-default | **0.002** | 50 |
| ingrain-llm-sidecar | **0.074** | 50 |
| **Δ (absolute)** | **+0.072** | |
| **Δ (relative)** | **+3307.3%** | |

## Per-question-type

| Type | n | hermes-default | ingrain-llm-sidecar | Δ |
|---|---:|---:|---:|---:|
| knowledge-update | 8 | 0.000 | 0.042 | +0.042 |
| multi-session | 10 | 0.006 | 0.106 | +0.100 |
| single-session-assistant | 8 | 0.000 | 0.000 | +0.000 |
| single-session-preference | 8 | 0.006 | 0.019 | +0.013 |
| single-session-user | 8 | 0.000 | 0.250 | +0.250 |
| temporal-reasoning | 8 | 0.000 | 0.021 | +0.021 |

## Win/loss summary

- ingrain-llm-sidecar wins (Δ > 0.05): **6**
- Ties (|Δ| ≤ 0.05): **44**
- hermes-default wins (Δ < -0.05): **0**

## Biggest swings

| Question | Type | hermes-default | ingrain-llm-sidecar | Δ |
|---|---|---:|---:|---:|
| `118b2229` | single-session-user | 0.00 | 1.00 | +1.00 |
| `1e043500` | single-session-user | 0.00 | 1.00 | +1.00 |
| `gpt4_d84a3211` | multi-session | 0.00 | 1.00 | +1.00 |
| `71315a70` | knowledge-update | 0.00 | 0.33 | +0.33 |
| `gpt4_2655b836` | temporal-reasoning | 0.00 | 0.17 | +0.17 |
| `8a2466db` | single-session-preference | 0.00 | 0.11 | +0.11 |

## Run metadata

- Baseline summary: `reports/longmemeval-s-50-stratified/hermes-default/summary.json`
- Treatment summary: `reports/longmemeval-s-50-stratified/ingrain-llm-sidecar/summary.json`
- Treatment probe: {'hermes_python': '/Users/benlloyd/.hermes/hermes-agent/venv/bin/python', 'hermes_root': '/Users/benlloyd/.hermes/hermes-agent', 'installed': True, 'use_llm_consolidator': True}

## Interpretation

ingrain-llm-sidecar **outperforms** hermes-default by +0.072 (+3307.3% relative) at n=50. With 6 per-question wins to 0 losses and 44 ties, the treatment is the better choice on this workload.
