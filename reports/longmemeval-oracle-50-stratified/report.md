# LongMemEval Oracle (n=50 stratified) comparison — ingrain-llm-sidecar vs hermes-default

n = 50 stratified questions, same answerer (Claude Code Sonnet via `claude --print`), same scorer (bidirectional substring + Jaccard).

## Headline

| Lane | Mean | n |
|---|---:|---:|
| hermes-default | **0.434** | 50 |
| ingrain-llm-sidecar | **0.588** | 50 |
| **Δ (absolute)** | **+0.154** | |
| **Δ (relative)** | **+35.6%** | |

## Per-question-type

| Type | n | hermes-default | ingrain-llm-sidecar | Δ |
|---|---:|---:|---:|---:|
| knowledge-update | 8 | 0.146 | 0.750 | +0.604 |
| multi-session | 10 | 0.200 | 0.358 | +0.158 |
| single-session-assistant | 8 | 1.000 | 1.000 | +0.000 |
| single-session-preference | 8 | 0.029 | 0.027 | -0.002 |
| single-session-user | 8 | 0.875 | 1.000 | +0.125 |
| temporal-reasoning | 8 | 0.412 | 0.452 | +0.040 |

## Win/loss summary

- ingrain-llm-sidecar wins (Δ > 0.05): **12**
- Ties (|Δ| ≤ 0.05): **38**
- hermes-default wins (Δ < -0.05): **0**

## Biggest swings

| Question | Type | hermes-default | ingrain-llm-sidecar | Δ |
|---|---|---:|---:|---:|
| `51a45a95` | single-session-user | 0.00 | 1.00 | +1.00 |
| `6a1eabeb` | knowledge-update | 0.00 | 1.00 | +1.00 |
| `6d550036` | multi-session | 0.00 | 1.00 | +1.00 |
| `830ce83f` | knowledge-update | 0.00 | 1.00 | +1.00 |
| `89941a93` | knowledge-update | 0.00 | 1.00 | +1.00 |
| `d7c942c3` | knowledge-update | 0.00 | 1.00 | +1.00 |
| `945e3d21` | knowledge-update | 0.17 | 1.00 | +0.83 |
| `b5ef892d` | multi-session | 0.00 | 0.50 | +0.50 |
| `gpt4_2655b836` | temporal-reasoning | 0.12 | 0.25 | +0.13 |
| `gpt4_2487a7cb` | temporal-reasoning | 0.00 | 0.10 | +0.10 |

## Run metadata

- Baseline summary: `reports/longmemeval-oracle-50-stratified/hermes-default/summary.json`
- Treatment summary: `reports/longmemeval-oracle-50-stratified/ingrain-llm-sidecar/summary.json`
- Treatment probe: {'hermes_python': '/Users/benlloyd/.hermes/hermes-agent/venv/bin/python', 'hermes_root': '/Users/benlloyd/.hermes/hermes-agent', 'installed': True, 'use_llm_consolidator': True}

## Interpretation

ingrain-llm-sidecar **outperforms** hermes-default by +0.154 (+35.6% relative) at n=50. With 12 per-question wins to 0 losses and 38 ties, the treatment is the better choice on this workload.
