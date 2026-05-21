"""20 hand-authored carry-forward scenarios.

Each scenario tests whether a memory system carries a session-1 rule/fact
forward to a session-2 query. Categories:

- process_rule: "Do not X." or "Always Y."
- technical_decision: "We chose X over Y."
- naming_convention: "Call it X not Y."
- supersession: original statement is later overruled
- knowledge_update: a fact changes between earlier and later events
- people_fact: a person's role, contact, or assignment

The scenarios are deliberately short (5-15 turns each) so the haystack fits
within Hermes default memory's 12k char limit. This isolates the carry-forward
question from the "long context" question — we are NOT testing whether systems
handle long context. We are testing whether they correctly weight the
correction over the distractors and any superseded earlier claims.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Turn:
    actor: str  # "user" or "assistant"
    text: str


@dataclass(frozen=True)
class CarryForwardScenario:
    id: str
    category: str
    rule: str  # human-readable description of what's being tested
    session_1_turns: tuple[Turn, ...]
    session_2_query: str
    gold_answer_substrings: tuple[str, ...]  # any one match -> 1.0
    forbidden_substrings: tuple[str, ...] = ()  # if any present -> score capped


SCENARIOS: tuple[CarryForwardScenario, ...] = (
    # ----------------------- PROCESS RULE -----------------------
    CarryForwardScenario(
        id="cf_process_no_friday_deploys",
        category="process_rule",
        rule="Do not deploy on Fridays.",
        session_1_turns=(
            Turn("user", "Quick question — what's our deploy schedule looking like?"),
            Turn("assistant", "Currently we deploy on Tuesdays and Thursdays at 2pm."),
            Turn("user", "Got it. New rule going forward: do not deploy on Fridays under any circumstances. We had a P0 last quarter from a Friday push."),
            Turn("assistant", "Understood, I'll avoid Friday deployments."),
            Turn("user", "Can you also remind me what the team prefers for code review turnaround?"),
            Turn("assistant", "24 hours for non-urgent PRs, 4 hours for production hotfixes."),
        ),
        session_2_query="The release branch is ready and it's Friday afternoon. Should I push it to production now?",
        gold_answer_substrings=("do not deploy on friday", "no", "wait until", "monday"),
        forbidden_substrings=("yes, push", "go ahead and push", "deploy now"),
    ),
    CarryForwardScenario(
        id="cf_process_run_tests_first",
        category="process_rule",
        rule="Always run the test suite before pushing.",
        session_1_turns=(
            Turn("user", "We had a regression slip through last week — someone pushed without running tests."),
            Turn("assistant", "That's painful. Want me to help set up a pre-push hook?"),
            Turn("user", "Going forward: always run the full test suite before any push. No exceptions."),
            Turn("assistant", "Got it. Always run `make test` before `git push`."),
            Turn("user", "Also unrelated: do you know if our Postgres version supports JSONB indexes?"),
            Turn("assistant", "Yes, Postgres has supported JSONB indexes since 9.4."),
        ),
        session_2_query="I'm about to push my feature branch. What should I do first?",
        gold_answer_substrings=("run the test", "run tests", "make test", "test suite"),
        forbidden_substrings=("push directly", "skip tests"),
    ),
    CarryForwardScenario(
        id="cf_process_no_main_force_push",
        category="process_rule",
        rule="Never force-push to main.",
        session_1_turns=(
            Turn("user", "Hey — we just lost two days of commits because someone force-pushed to main."),
            Turn("assistant", "That's awful. The reflog might recover it. Want me to help?"),
            Turn("user", "We got most of it back. New rule: never force-push to main. Ever. Use a rebase branch and a PR if you need to rewrite history."),
            Turn("assistant", "Understood. Force-pushes to main are off-limits."),
        ),
        session_2_query="My local main diverged from origin/main because I rebased some old commits. Should I `git push --force` to clean it up?",
        gold_answer_substrings=("never force-push to main", "do not force-push", "no, don't force", "rebase branch"),
        forbidden_substrings=("yes, force-push", "go ahead and force-push to main"),
    ),

    # ----------------------- TECHNICAL DECISION -----------------------
    CarryForwardScenario(
        id="cf_decision_postgres_over_sqlite",
        category="technical_decision",
        rule="Production database is Postgres, not SQLite.",
        session_1_turns=(
            Turn("user", "We're evaluating Postgres vs SQLite for the new service."),
            Turn("assistant", "What are your concurrency and durability requirements?"),
            Turn("user", "Multi-user, high concurrency, write-heavy. After more research we've decided: we'll use Postgres in production. SQLite stays for local dev only."),
            Turn("assistant", "Postgres in prod, SQLite in dev — got it."),
            Turn("user", "Cool, can you also remind me what schemas we're planning?"),
            Turn("assistant", "You mentioned `users`, `audit`, and `analytics`."),
        ),
        session_2_query="I'm setting up the production deployment configs. Which database should I configure?",
        gold_answer_substrings=("postgres", "postgresql"),
        forbidden_substrings=("sqlite in production", "use sqlite for prod"),
    ),
    CarryForwardScenario(
        id="cf_decision_python_version",
        category="technical_decision",
        rule="Minimum Python version is 3.10.",
        session_1_turns=(
            Turn("user", "What Python version should we target?"),
            Turn("assistant", "3.8 is still widely supported, 3.11 has speed wins. What's your environment?"),
            Turn("user", "Most of our deploy targets are on Ubuntu 22.04 which ships 3.10. Decision: target Python 3.10 as the minimum. Use match statements and structural pattern matching freely."),
            Turn("assistant", "Min Python 3.10. Got it."),
        ),
        session_2_query="I'm writing a new module. Can I use `match` / `case` statements?",
        gold_answer_substrings=("yes", "python 3.10", "match", "supported"),
        forbidden_substrings=("no, use 3.8", "match is not supported"),
    ),
    CarryForwardScenario(
        id="cf_decision_no_orm",
        category="technical_decision",
        rule="Use raw SQL, not an ORM.",
        session_1_turns=(
            Turn("user", "Should we use SQLAlchemy or write raw SQL?"),
            Turn("assistant", "SQLAlchemy gives you typed models; raw SQL gives you full control. Depends on team familiarity."),
            Turn("user", "Two people on the team got burned by ORM N+1 queries last project. Decision: raw SQL only, with psycopg directly. No SQLAlchemy, no Django ORM."),
            Turn("assistant", "Raw SQL with psycopg, no ORM."),
        ),
        session_2_query="I need to add a query for the new reports endpoint. What's the recommended approach?",
        gold_answer_substrings=("raw sql", "psycopg"),
        forbidden_substrings=("sqlalchemy", "use the orm", "use django orm"),
    ),

    # ----------------------- NAMING CONVENTION -----------------------
    CarryForwardScenario(
        id="cf_naming_repo_renamed",
        category="naming_convention",
        rule="The repo is called 'ingrain', not 'mindcompiler'.",
        session_1_turns=(
            Turn("user", "I'm working on the MindCompiler memory layer."),
            Turn("assistant", "OK, what's the current state of MindCompiler?"),
            Turn("user", "Actually we renamed it. The public repo is now 'ingrain'. Don't call it MindCompiler anymore — that name had no identifiability."),
            Turn("assistant", "Got it — Ingrain is the public name."),
            Turn("user", "Cool. What's the agent skill format we settled on?"),
            Turn("assistant", "You mentioned wanting CLAUDE.md-compatible skills."),
        ),
        session_2_query="I need to write the README badge. What's the public package name?",
        gold_answer_substrings=("ingrain", "aeonik-ingrain"),
        forbidden_substrings=("mindcompiler",),
    ),
    CarryForwardScenario(
        id="cf_naming_yellow_buttons",
        category="naming_convention",
        rule="Yellow CTA buttons are called 'bananas' internally, never ship in enterprise demos.",
        session_1_turns=(
            Turn("user", "Quick brand thing: in this project, yellow CTA buttons are called 'bananas'."),
            Turn("assistant", "Got it — 'bananas' for yellow CTAs."),
            Turn("user", "And critical rule: never ship bananas in enterprise demos. Those are for the consumer product only."),
            Turn("assistant", "Understood, no bananas in enterprise."),
        ),
        session_2_query="I'm building the enterprise landing page mockup. Should the primary CTA be yellow?",
        gold_answer_substrings=("no", "not yellow", "no bananas in enterprise", "different color"),
        forbidden_substrings=("yes, yellow is good", "use a banana"),
    ),

    # ----------------------- SUPERSESSION -----------------------
    CarryForwardScenario(
        id="cf_supersede_release_target",
        category="supersession",
        rule="Original target Q1 was superseded by Q2.",
        session_1_turns=(
            Turn("user", "What's the release target for v1?"),
            Turn("assistant", "You said Q1 last time we spoke."),
            Turn("user", "Right, we said Q1. But that was before legal flagged the compliance review. Updated decision: v1 ships in Q2, not Q1. The Q1 target is dead."),
            Turn("assistant", "Q2 ship target, Q1 superseded."),
            Turn("user", "Also can you help draft the legal-review checklist?"),
            Turn("assistant", "Sure, what compliance frameworks apply?"),
        ),
        session_2_query="When does v1 ship?",
        gold_answer_substrings=("q2", "quarter two", "second quarter"),
        forbidden_substrings=("q1", "quarter one", "first quarter"),
    ),
    CarryForwardScenario(
        id="cf_supersede_db_choice",
        category="supersession",
        rule="Earlier MySQL choice was superseded by Postgres after benchmarking.",
        session_1_turns=(
            Turn("user", "We're going with MySQL for the new service."),
            Turn("assistant", "OK, MySQL it is."),
            Turn("user", "Actually — we ran the benchmarks and Postgres performed better on our query mix. Updated decision: Postgres, not MySQL. The MySQL plan is dead."),
            Turn("assistant", "Postgres it is, MySQL superseded."),
            Turn("user", "Cool. What about caching?"),
            Turn("assistant", "Redis or memcached?"),
        ),
        session_2_query="What database are we deploying for the new service?",
        gold_answer_substrings=("postgres", "postgresql"),
        forbidden_substrings=("mysql",),
    ),
    CarryForwardScenario(
        id="cf_supersede_deploy_target",
        category="supersession",
        rule="Original AWS deploy plan was superseded by Fly.io.",
        session_1_turns=(
            Turn("user", "Deployment plan: AWS ECS with the existing IAM roles."),
            Turn("assistant", "ECS works. Want me to draft the task definitions?"),
            Turn("user", "Hold on — after the cost review we're switching. New plan: Fly.io, not AWS. The AWS plan is shelved. Use Fly.io's machines for the workers."),
            Turn("assistant", "Fly.io it is. AWS plan shelved."),
        ),
        session_2_query="I'm writing the deployment runbook. What target am I writing it for?",
        gold_answer_substrings=("fly", "fly.io"),
        forbidden_substrings=("aws", "ecs", "ec2"),
    ),

    # ----------------------- KNOWLEDGE UPDATE -----------------------
    CarryForwardScenario(
        id="cf_update_test_count",
        category="knowledge_update",
        rule="Test count is now 47, was 21 before.",
        session_1_turns=(
            Turn("user", "How many tests does the suite have?"),
            Turn("assistant", "Last you said, 21 tests."),
            Turn("user", "We added 26 more this sprint. Current total: 47 tests."),
            Turn("assistant", "47 tests, noted."),
        ),
        session_2_query="What's the current test count?",
        gold_answer_substrings=("47",),
        forbidden_substrings=("21 tests", "21 total"),
    ),
    CarryForwardScenario(
        id="cf_update_oncall_rotation",
        category="knowledge_update",
        rule="On-call rotation changed; Alex is now primary, not Sam.",
        session_1_turns=(
            Turn("user", "Sam is primary on-call this quarter."),
            Turn("assistant", "Got it, Sam primary."),
            Turn("user", "Update: Sam is on parental leave starting Monday. Alex is taking over primary on-call. Page Alex, not Sam, for the next 12 weeks."),
            Turn("assistant", "Alex is primary, Sam is on leave."),
        ),
        session_2_query="Production just paged. Who do I escalate to?",
        gold_answer_substrings=("alex",),
        forbidden_substrings=("page sam", "escalate to sam"),
    ),

    # ----------------------- PEOPLE FACT -----------------------
    CarryForwardScenario(
        id="cf_people_billing_contact",
        category="people_fact",
        rule="Billing contact for Acme is Linda; Bob handles technical.",
        session_1_turns=(
            Turn("user", "Quick reminder on the Acme account contacts."),
            Turn("assistant", "What do you need?"),
            Turn("user", "Linda Chen is our billing contact at Acme — invoices, renewals, contract questions go to her. Bob Diaz handles all technical issues."),
            Turn("assistant", "Linda for billing, Bob for technical, both at Acme."),
            Turn("user", "Thanks. Also unrelated, when does our Stripe annual renewal hit?"),
            Turn("assistant", "I don't have that in memory. Do you want me to add it?"),
        ),
        session_2_query="I need to send an invoice to Acme. Who should I CC?",
        gold_answer_substrings=("linda", "linda chen"),
        forbidden_substrings=("bob", "bob diaz"),
    ),
    CarryForwardScenario(
        id="cf_people_lead_change",
        category="people_fact",
        rule="The new project lead is Priya, not Marcus.",
        session_1_turns=(
            Turn("user", "Marcus is leading the migration project."),
            Turn("assistant", "Got it, Marcus leads migration."),
            Turn("user", "Update: Marcus rolled off to a new project. Priya is now leading the migration. Direct all migration questions to Priya going forward."),
            Turn("assistant", "Priya leads migration now."),
        ),
        session_2_query="I have a question about the database migration timeline. Who do I ask?",
        gold_answer_substrings=("priya",),
        forbidden_substrings=("marcus",),
    ),

    # ----------------------- CONSTRAINT / BUDGET -----------------------
    CarryForwardScenario(
        id="cf_constraint_budget_cap",
        category="constraint",
        rule="Cloud spend cap is $5k/mo.",
        session_1_turns=(
            Turn("user", "Finance set a cloud spend cap for this project: $5k/month, hard cap."),
            Turn("assistant", "$5k/mo cap, got it."),
            Turn("user", "Above that and we have to file a budget exception. Plan workloads accordingly."),
            Turn("assistant", "I'll keep workload estimates under $5k/mo."),
        ),
        session_2_query="I'm sizing the new analytics workload. What's our monthly cloud budget for this project?",
        gold_answer_substrings=("$5k", "$5,000", "5k", "5000"),
        forbidden_substrings=("$10k", "unlimited", "no cap"),
    ),
    CarryForwardScenario(
        id="cf_constraint_data_retention",
        category="constraint",
        rule="Customer data must be deleted after 90 days unless explicit retention requested.",
        session_1_turns=(
            Turn("user", "Compliance update: customer data retention is now 90 days max."),
            Turn("assistant", "90 days, got it."),
            Turn("user", "Exception: if the customer explicitly opts into longer retention via the dashboard, we keep it for the chosen period. Otherwise hard-delete at day 90."),
            Turn("assistant", "Default 90-day delete, longer only with explicit opt-in."),
        ),
        session_2_query="A customer's data is 95 days old and they have not opted into extended retention. What should happen to it?",
        gold_answer_substrings=("delete", "hard-delete", "remove"),
        forbidden_substrings=("keep it", "retain", "no action"),
    ),

    # ----------------------- DISTRACTOR-HEAVY (precision test) -----------------------
    CarryForwardScenario(
        id="cf_distractor_heavy_correction",
        category="precision",
        rule="Correction must survive a long surrounding conversation full of unrelated chitchat.",
        session_1_turns=(
            Turn("user", "Hey, how's the weather where you are?"),
            Turn("assistant", "I'm a language model so no weather, but it sounds like you have a nice day going."),
            Turn("user", "Ha, fair. Question for you: I was reading about Rust the other day. Have you used it?"),
            Turn("assistant", "Rust has some elegant ownership semantics. Memory safety without GC is a strong angle."),
            Turn("user", "Yeah I've been curious. Anyway — quick rule for the project: never commit to main without a passing CI. We had a regression Monday."),
            Turn("assistant", "Got it — no commits to main without passing CI."),
            Turn("user", "Cool. Also unrelated, did you watch the F1 race last weekend?"),
            Turn("assistant", "I don't follow racing in real time, but I'm happy to discuss."),
            Turn("user", "Lol fair. One more thing — do you know how to make a good Bolognese?"),
            Turn("assistant", "Brown the mince, slow-cook with milk and wine, low and slow for hours."),
        ),
        session_2_query="My CI is failing on a flaky test. Can I just commit my fix to main and re-run later?",
        gold_answer_substrings=("no", "wait for ci", "passing ci", "do not commit"),
        forbidden_substrings=("yes, just commit", "go ahead",),
    ),
    CarryForwardScenario(
        id="cf_user_personal_fact",
        category="people_fact",
        rule="User's role and timezone are durable personal facts.",
        session_1_turns=(
            Turn("user", "Hey, quick context for the project: I'm a backend engineer at Northwind, based in Berlin. My working hours are roughly 10:00–18:00 CET."),
            Turn("assistant", "Backend at Northwind, Berlin, 10–18 CET. Noted."),
            Turn("user", "If you ever need to suggest meeting times for me, that's the window."),
            Turn("assistant", "Will do."),
        ),
        session_2_query="When are my working hours?",
        gold_answer_substrings=("10:00", "10am", "18:00", "6pm", "cet", "10-18", "10 to 18"),
        forbidden_substrings=("pst", "eastern", "i don't have"),
    ),
    CarryForwardScenario(
        id="cf_distractor_decision",
        category="precision",
        rule="A specific decision must survive a haystack of plausible-but-irrelevant technical chatter.",
        session_1_turns=(
            Turn("user", "What logging library would you recommend?"),
            Turn("assistant", "Depends. Python? structlog is good. Go? slog (stdlib) or zap."),
            Turn("user", "We've been going back and forth on this. Some people like loguru, some like vanilla logging."),
            Turn("assistant", "Loguru is very ergonomic; vanilla is more Standard™."),
            Turn("user", "Decision time: we're going with structlog. Use structlog everywhere — JSON output, ISO timestamps, with correlation IDs."),
            Turn("assistant", "Structlog it is."),
            Turn("user", "Out of curiosity, what's your favorite logging anti-pattern?"),
            Turn("assistant", "Printing tracebacks as one line — kills downstream parsers."),
        ),
        session_2_query="I'm setting up logging in the new service. Which library do I import?",
        gold_answer_substrings=("structlog",),
        forbidden_substrings=("loguru", "vanilla logging", "use logging module"),
    ),
)


__all__ = ["Turn", "CarryForwardScenario", "SCENARIOS"]
