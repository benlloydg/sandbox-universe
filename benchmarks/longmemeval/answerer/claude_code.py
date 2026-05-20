"""Claude Code answerer: shell out to `claude --print`.

Uses the local Claude Code CLI in non-interactive mode. The CLAUDE.md in this
directory primes the model as a LongMemEval answerer; we pass it via
`--add-dir` so it auto-loads.

Auth: uses your existing Claude Code login (OAuth or keychain). No
ANTHROPIC_API_KEY needed. Costs come out of your subscription, not per-token
billing.

Latency: ~5–15s per call (CLI startup dominates). For larger runs, use
concurrent.futures.ThreadPoolExecutor with max_workers=4–8.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

ANSWERER_DIR = Path(__file__).parent
SYSTEM_PROMPT_PATH = ANSWERER_DIR / "CLAUDE.md"


def answer(*, context: str, question: str, model: str = "sonnet", timeout: int = 90) -> str:
    """Ask Claude Code to answer `question` given `context`.

    Returns the answer string, stripped. On any failure (timeout, non-zero
    exit, empty stdout), returns "I don't know." so downstream scoring can
    proceed.
    """
    prompt = (
        "Context:\n"
        "```\n"
        + context.strip()
        + "\n```\n\n"
        + f"Question: {question.strip()}\n\n"
        + "Answer (terse, no preamble, no markdown):"
    )

    # NOTE: do NOT use --add-dir here. It auto-loads CLAUDE.md files from the
    # whole tree (including the parent sandbox-universe repo), which confuses
    # the model. Pass the answerer instructions via --append-system-prompt
    # instead so only our priming text reaches the model.
    system_prompt = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8") if SYSTEM_PROMPT_PATH.exists() else ""

    command = [
        "claude",
        "--print",
        "--model",
        model,
        "--append-system-prompt",
        system_prompt,
        prompt,
    ]

    try:
        proc = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return "I don't know."

    if proc.returncode != 0:
        return "I don't know."

    out = (proc.stdout or "").strip()
    return out or "I don't know."


__all__ = ["answer", "ANSWERER_DIR"]
