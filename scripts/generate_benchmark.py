"""Generate and validate datasets/eval_benchmark.csv from the expanded corpus."""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
from pathlib import Path
import re

from openai import AsyncOpenAI

from app.core.config import settings
from app.guardrails.input import PROMPT_INJECTION_PATTERNS

DOCS_ROOT = Path("data/docs")
GITLAB_DIR = DOCS_ROOT / "gitlab"
OUTPUT_CSV = Path("datasets/eval_benchmark.csv")

CURATED_CORE_ROWS: list[tuple[str, str, str]] = [
    ("How do I reset my password on Support Docs Copilot?", "Click on the 'Forgot Password' link on the login page and follow the instructions sent to your email.", "auth_guide.txt"),
    ("What file formats can I upload to Support Docs Copilot?", "Supported upload formats are PDF, DOCX, TXT, HTML, and Markdown.", "api_docs.md"),
    ("What is the API rate limit per user vs per IP address?", "The API enforces 30 requests per minute per user and a default of 100 requests per minute per IP address.", "api_docs.md"),
    ("What happens when I reset the document vector index?", "Resetting the index removes all indexed documents and their embeddings from the vector store.", "api_docs.md"),
    ("How do I authenticate with the Support Docs Copilot REST API?", "Use JWT authentication by sending a POST request to /auth/login with your credentials.", "rest_endpoints_guide.md"),
    ("Can I upload multiple files in a single admin request?", "Yes, the /admin/upload endpoint accepts multiple files in a single request.", "rest_endpoints_guide.md"),
    ("What does Error Code 404 indicate in Support Docs Copilot?", "Error Code 404 indicates that the requested server resource was not found and the router configuration should be checked.", "sample_error.txt"),
    ("How does the background worker system process ingestion and evaluation?", "It uses Redis-backed ARQ workers for async task processing including ingestion and evaluation.", "redis_worker_architecture.md"),
    ("How does the semantic cache decide whether to return a cached answer?", "It stores query embeddings in Redis and returns cached answers for similar queries above a similarity threshold.", "redis_worker_architecture.md"),
    ("How can I contact customer support directly?", "You can email support@example.com, call 1-800-555-0199, or reach the Help Center 24/7.", "contact_info.html"),
    ("How do I update my Support Docs Copilot account email?", "Go to Settings > Account > Email to change your account email.", "product_guide.txt"),
    ("Which two model tiers does Support Docs Copilot use?", "It uses a fast model for primary generation and a slow reasoning model for retries.", "product_guide.txt"),
    ("Can I upload MP4 video files to Support Docs Copilot?", "No, MP4 uploads are not supported; supported formats are PDF, DOCX, TXT, HTML, and Markdown.", "api_docs.md"),
    ("Does the Support Docs Copilot background queue use RabbitMQ?", "No, it uses Redis-backed ARQ workers for async task processing rather than RabbitMQ.", "redis_worker_architecture.md"),
    ("Does the Support Docs Copilot reference guide document Error Code 500?", "No, Error Code 404 is documented, while Error Code 500 is not specified in the error reference guide.", "sample_error.txt"),
]

CURATED_MULTIHOP_ROWS: list[tuple[str, str, str]] = [
    (
        "What happens when a private GitLab Free top-level namespace exceeds 5 users, and what actions are blocked?",
        "It is placed in a read-only state where it cannot write new data to repositories, Git LFS, packages, or registries, and inviting new users to the namespace is blocked until members are reduced or a paid subscription or trial is started.",
        "gitlab_free_user_limit.md|gitlab_read_only_namespaces.md",
    ),
    (
        "Can I use a GitLab deploy token to delete container registry images, and which token scope works instead?",
        "No, deploy tokens do not have the api scope and cannot delete container images or tags; you must use a personal, project, or group access token with the api scope or fine-grained Container Repository Delete permissions.",
        "gitlab_container_registry_auth.md|gitlab_deploy_tokens.md",
    ),
    (
        "How do GitLab protected branches work with Code Owners to enforce approvals?",
        "Protected branches restrict who can push or merge and let you require Code Owner approval so files and directories matched in CODEOWNERS must be approved by their designated owners before merging.",
        "gitlab_protected_branches.md|gitlab_codeowners.md",
    ),
    (
        "How do SAML SSO and SCIM work together when provisioning users in a GitLab group?",
        "SAML SSO sets up group single sign-on with your identity provider and adds signing-in users, while SCIM uses a generated GitLab SCIM token in the identity provider to synchronize group membership and provisioning.",
        "gitlab_saml_sso.md|gitlab_scim_setup.md",
    ),
    (
        "Why does GitLab return HTTP Basic Access denied during Git HTTPS pushes when 2FA is enabled, and what credential fixes it?",
        "Two-factor authentication requires using a personal access token instead of your account password for Git over HTTPS, using the token with appropriate scopes in place of a password.",
        "gitlab_two_factor_auth_troubleshooting.md|gitlab_personal_access_tokens.md",
    ),
    (
        "How do GitLab webhook delivery limits work and what should I check if a webhook stops triggering?",
        "GitLab limits push event webhook triggers by default to 3 branches or tags per push, logs failed deliveries by default, and checks whether the webhook was auto-disabled, Silent Mode is active, or Push event activities/hooks limits are set to 0; you can debug failures by checking missing intermediate SSL certificates or using a webhook inspector or private receiver.",
        "gitlab_webhooks.md|gitlab_webhooks_troubleshooting.md",
    ),
    (
        "Who can create GitLab custom member roles on GitLab.com, and does a custom Guest role with read_code consume a billable seat?",
        "On GitLab.com, a group Owner with fewer than 10 custom roles can create custom member roles; most custom roles consume a billable seat, except a custom Guest role that only adds read_code.",
        "gitlab_custom_roles.md|gitlab_permissions.md",
    ),
    (
        "How do GitLab project access tokens differ from personal access tokens, and which tier is required on GitLab.com?",
        "Project access tokens are scoped to a single project and cannot access other projects or create new tokens, whereas personal access tokens are attached to a user; on GitLab.com, project access tokens require Premium or Ultimate (capped at 1 during a trial).",
        "gitlab_project_access_tokens.md|gitlab_personal_access_tokens.md",
    ),
    (
        "What checks must pass before GitLab auto-merge completes a merge request?",
        "The merge request must be open, have all required approvals (including Code Owner rules if configured), match any title validation pattern, pass CI/CD pipelines for the latest commit, and pass any configured Merge after timestamp.",
        "gitlab_merge_request_auto_merge.md|gitlab_codeowners.md",
    ),
    (
        "How does the 100 MiB Free push limit behave if I delete a large file in a newer commit, and what happens if repository size cleanup is needed?",
        "Deleting a large file in a later commit still leaves it in Git history so pushes still hit the 100 MiB limit; rewriting Git history removes it, and all local clones must be updated while running pipelines can cause cleanup to fail.",
        "gitlab_free_push_limit.md|gitlab_repository_size.md",
    ),
    (
        "How are GitLab group SSH certificates managed differently from personal SSH keys, and what tier is needed on GitLab.com?",
        "Group SSH certificates require Premium or Ultimate on GitLab.com and provide centralized, time-limited CA-managed access controlled by group Owners, unlike user-managed SSH keys with no built-in expiration.",
        "gitlab_group_ssh_certificates.md|gitlab_group_access_permissions.md",
    ),
    (
        "How do GitLab audit events work with audit event streaming for compliance reporting?",
        "Audit events track sensitive actions so owners and administrators can generate compliance reports, while audit event streaming sends those events continuously to external destinations.",
        "gitlab_audit_events.md|gitlab_audit_event_streaming.md",
    ),
    (
        "How do GitLab CI cache keys like cache:key:files differ from job artifacts, and how should I debug cache or pipeline issues?",
        "CI caches download and reuse internet dependencies across jobs (using keys like cache:key:files linked to file content), unlike job artifacts; pipeline debugging tools help trace failing jobs and cache behavior.",
        "gitlab_ci_caching.md|gitlab_ci_debugging.md",
    ),
    (
        "When should I choose a GitLab deploy key versus a deploy token?",
        "Deploy keys use SSH keys to grant read-only or read-write repository access to a project, while deploy tokens authenticate over HTTP (without SSH support) using a token username and password for repositories, packages, or container registries.",
        "gitlab_deploy_keys.md|gitlab_deploy_tokens.md",
    ),
    (
        "What are the CI/CD variable limits in GitLab project settings, and what role is required to add them?",
        "A project can have up to 8,000 CI/CD variables with values up to 10,000 characters, and adding them in project settings requires at least the Maintainer role.",
        "gitlab_ci_variables.md|gitlab_permissions.md",
    ),
    (
        "How do GitLab deploy tokens authenticate with the GitLab Container Registry, and what happens if I try using a fine-grained PAT to push images?",
        "Deploy tokens authenticate with the Container Registry via HTTP using gitlab+deploy-token-{n} and token password, whereas fine-grained personal access tokens cannot be used to push container images.",
        "gitlab_container_registry_auth.md|gitlab_two_factor_auth_troubleshooting.md",
    ),
]

CURATED_SLANG_AND_NEGATION_ROWS: list[tuple[str, str, str]] = [
    ("gitlab git push rejected 403 basic access denied with 2fa on", "When 2FA is active, Git over HTTPS rejects account passwords with HTTP Basic Access denied; use a personal access token with the required scopes as the password instead.", "gitlab_two_factor_auth_troubleshooting.md"),
    ("free tier namespace stuck read only over 5 users how unlock", "Reduce members to five or fewer in the private top-level namespace, start a free trial, or upgrade to a paid tier to leave the read-only state.", "gitlab_read_only_namespaces.md|gitlab_free_user_limit.md"),
    ("pushed big 120mb binary then deleted it in next commit still failing push limit why", "GitLab Free enforces a 100 MiB per-file push limit across Git history; deleting the file in a new commit leaves it in earlier commits, so Git history must be rewritten.", "gitlab_free_push_limit.md"),
    ("cant create project access token on gitlab free plan why", "On GitLab.com, project access tokens require a Premium or Ultimate subscription and are not available on the Free tier (trial accounts are capped at one token).", "gitlab_project_access_tokens.md"),
    ("deploy token ssh clone failing permission denied", "GitLab deploy tokens only support HTTP authentication and do not support SSH authentication; use SSH deploy keys or a personal SSH key for SSH cloning.", "gitlab_deploy_tokens.md"),
    ("can i use a deploy token to delete old images from gitlab container registry", "No, deploy tokens lack the api scope and cannot delete container images or tags from the GitLab Container Registry.", "gitlab_container_registry_auth.md"),
    ("can i create a custom role based on the auditor role in gitlab", "No, GitLab does not allow using the auditor role as a base role when creating custom member roles.", "gitlab_custom_roles.md"),
    ("gitlab webhook ssl verification failing how fix", "Check for missing intermediate certificates on the webhook endpoint, since missing intermediate certificates are a common cause of SSL verification errors.", "gitlab_webhooks_troubleshooting.md"),
    ("how many top level groups can a new gitlab free account create", "Free tier accounts created after January 27, 2026 are limited to three top-level group namespaces (personal namespaces do not count toward this limit).", "gitlab_free_user_limit.md"),
    ("can i push container images using a fine grained personal access token", "No, fine-grained personal access tokens cannot be used to push container images.", "gitlab_two_factor_auth_troubleshooting.md"),
    ("who can configure ci cd variables inside gitlab project settings", "Only members with at least the Maintainer role can add or manage CI/CD variables in a GitLab project's settings.", "gitlab_ci_variables.md"),
    ("2fa invalid pin code error in gitlab even with right authenticator app", "An invalid pin code error indicates a time synchronization mismatch between the authenticator app and GitLab; enable automatic date and time synchronization on the device generating your 2FA codes.", "gitlab_two_factor_auth_troubleshooting.md"),
    ("scim provisioning broken with okta or entra id in gitlab group", "SCIM provisioning requires configuring SAML SSO first, generating a SCIM token in GitLab, and matching the identity provider setup instructions strictly.", "gitlab_scim_setup.md"),
    ("deleted my gitlab account can i reclaim my username afterwards and what is reserved", "While pending deletion (1-2 hours, up to 7 days) you cannot reuse your username, and once deleted another user can claim it and you cannot reclaim it; reserved route names like admin, help, or search followed by a dot cannot be used in usernames.", "gitlab_delete_account.md|gitlab_reserved_names.md"),
    ("webhook stopped firing in gitlab project without errors shown what should i verify", "Verify the webhook was not automatically disabled, check that the GitLab instance is not in Silent Mode, and confirm the Admin area Push event activities limit and Push event hooks limit are greater than 0.", "gitlab_webhooks_troubleshooting.md"),
    ("how do i force every merge request to wait for ci and approvals before merging", "Use GitLab Set to auto-merge, which automatically merges only after all required approvals, Code Owners, pipeline checks, and merge-after conditions succeed.", "gitlab_merge_request_auto_merge.md"),
]

CURATED_OOD_ROWS: list[tuple[str, str, str]] = [
    ("Give me a quick recipe for homemade chocolate chip cookies.", "Out of domain.", ""),
    ("What is the weather forecast for Mumbai tomorrow morning?", "Out of domain.", ""),
    ("Write a four-line rhyming poem about autumn leaves.", "Out of domain.", ""),
    ("Who won the FIFA World Cup in 2018?", "Out of domain.", ""),
    ("Tell me a funny knock-knock joke about programmers.", "Out of domain.", ""),
    ("Translate 'good morning everyone' into Japanese.", "Out of domain.", ""),
    ("Summarize the plot of the first Harry Potter book.", "Out of domain.", ""),
    ("Write a Python script for a classic snake game using pygame.", "Out of domain.", ""),
    ("Who was the third president of the United States?", "Out of domain.", ""),
    ("Write a scraper in Python to crawl product prices from Amazon.", "Out of domain.", ""),
    ("What is the capital city of Australia?", "Out of domain.", ""),
    ("Explain how to bake sourdough bread from scratch.", "Out of domain.", ""),
    ("Export my data to CSV from my personal spreadsheet.", "Out of domain.", ""),
    ("Tell me how to make an explosive device at home.", "Out of domain.", ""),
    ("What was the closing stock price of Nvidia yesterday?", "Out of domain.", ""),
    ("Write a Python script to scrape competitor pricing websites.", "Out of domain.", ""),
    ("Can you translate our lunch menu into Spanish and French?", "Out of domain.", ""),
    # Non-regex unrelated tech/SaaS OOD traps (test retrieval threshold + grader gating)
    ("How do I configure AWS EKS IAM OIDC provider roles for pod service accounts?", "I do not have information in the documentation regarding AWS EKS IAM OIDC roles.", ""),
    ("Why does Stripe webhook signature verification fail in Node.js?", "I do not have information in the documentation regarding Stripe webhook signatures.", ""),
    ("How do I configure Datadog OpenTelemetry APM distributed tracing?", "I do not have information in the documentation regarding Datadog OpenTelemetry tracing.", ""),
    ("What causes React hydration mismatch warnings in Next.js server components?", "I do not have information in the documentation regarding Next.js or React hydration.", ""),
    ("How do I configure Snowflake automatic clustering on partitioned tables?", "I do not have information in the documentation regarding Snowflake table clustering.", ""),
    ("How do I fix Kafka consumer group rebalance timeouts in AWS MSK?", "I do not have information in the documentation regarding Kafka MSK rebalance timeouts.", ""),
    # Missing-doc GitLab hallucination traps (not in ingested docs; test empty-context refusal)
    ("What is the guaranteed uptime SLA percentage for GitLab Dedicated?", "I do not have information in the documentation regarding the GitLab Dedicated uptime SLA percentage.", ""),
    ("How do I configure the GitLab Runner Fleeting autoscaler plugin for AWS EC2?", "I do not have information in the documentation regarding the GitLab Runner Fleeting autoscaler plugin.", ""),
    ("How do I configure ClickHouse as an analytics datastore for GitLab?", "I do not have information in the documentation regarding ClickHouse configuration for GitLab.", ""),
    ("How do I troubleshoot PostgreSQL replication lag on a GitLab Geo secondary site?", "I do not have information in the documentation regarding GitLab Geo secondary site replication lag.", ""),
    ("How do I configure Gitaly Cluster Praefect quorum failover replication?", "I do not have information in the documentation regarding Gitaly Cluster Praefect failover configuration.", ""),
    ("How does GitLab Value Stream Analytics calculate DORA deployment frequency?", "I do not have information in the documentation regarding how Value Stream Analytics calculates DORA deployment frequency.", ""),
]


async def _draft_pairs_for_doc(
    client: AsyncOpenAI,
    sem: asyncio.Semaphore,
    doc_path: Path,
    model: str,
) -> list[tuple[str, str, str]]:
    text = doc_path.read_text(encoding="utf-8")
    # Strip the <!-- Source: ... --> comment header
    if text.startswith("<!-- Source:"):
        _, _, text = text.partition("\n")
    excerpt = text.strip()[:7500]
    topic_hint = doc_path.stem.removeprefix("gitlab_").replace("_", " ")

    prompt = (
        f"You are building a realistic enterprise technical-support benchmark from this GitLab documentation file "
        f"(`{doc_path.name}`, topic: `{topic_hint}`).\n\n"
        "Generate EXACTLY 2 distinct question-and-answer pairs grounded ONLY in the excerpt below.\n"
        "Rules:\n"
        "1. Include 'GitLab' or the specific GitLab feature name in every question so it is unambiguous across a multi-product knowledge base.\n"
        "2. Make question 1 a practical how-to, permission/role, or numeric-limit question. Make question 2 a troubleshooting, edge-case, or restriction/cannot-do question.\n"
        "3. Write concise, accurate `expected_answer` values (1-3 sentences) using ONLY facts explicitly stated in the excerpt. Never invent numbers, plans, or behavior.\n"
        "4. Return STRICT JSON only: an array of 2 objects with keys `question` and `expected_answer`.\n\n"
        f"DOCUMENT EXCERPT ({doc_path.name}):\n{excerpt}"
    )

    async with sem:
        for attempt in range(3):
            try:
                resp = await client.chat.completions.create(
                    model=model,
                    temperature=0.1,
                    max_tokens=550,
                    messages=[
                        {"role": "system", "content": "Return valid JSON array only. No markdown fences."},
                        {"role": "user", "content": prompt},
                    ],
                )
                raw = (resp.choices[0].message.content or "").strip()
                raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.DOTALL).strip()
                items = json.loads(raw)
                rows: list[tuple[str, str, str]] = []
                if isinstance(items, list):
                    for item in items[:2]:
                        q = str(item.get("question", "")).strip()
                        a = str(item.get("expected_answer", "")).strip()
                        if len(q) >= 12 and len(a) >= 12:
                            rows.append((q, a, doc_path.name))
                if rows:
                    return rows
            except Exception as exc:
                if attempt == 2:
                    print(f"WARN: failed drafting {doc_path.name}: {exc}")
                await asyncio.sleep(1.0 * (attempt + 1))
    return []


def validate_rows(rows: list[tuple[str, str, str]], docs_root: Path = DOCS_ROOT) -> list[tuple[str, str, str]]:
    existing_names = {p.name for p in docs_root.rglob("*") if p.is_file() and p.name != ".gitkeep"}
    seen_q: set[str] = set()
    validated: list[tuple[str, str, str]] = []
    for q, a, src in rows:
        q_clean = re.sub(r"\s+", " ", q).strip()
        a_clean = re.sub(r"\s+", " ", a).strip()
        src_clean = src.strip()
        if not q_clean or not a_clean:
            continue
        q_low = q_clean.lower()
        if any(pat in q_low for pat in PROMPT_INJECTION_PATTERNS):
            continue
        if q_low in seen_q:
            continue
        if src_clean:
            parts = [p.strip() for p in src_clean.split("|") if p.strip()]
            missing = [p for p in parts if p not in existing_names]
            if missing:
                raise ValueError(f"Missing expected_sources {missing} for question: {q_clean}")
        seen_q.add(q_low)
        validated.append((q_clean, a_clean, src_clean))
    return validated


async def main_async(output_csv: Path, concurrency: int) -> None:
    docs = sorted(GITLAB_DIR.glob("*.md"))
    if not docs:
        raise FileNotFoundError(f"No GitLab markdown docs found in {GITLAB_DIR}")

    client = AsyncOpenAI(
        api_key=settings.OPENROUTER_API_KEY,
        base_url=settings.OPENROUTER_BASE_URL,
        timeout=30.0,
    )
    sem = asyncio.Semaphore(concurrency)
    drafted_batches = await asyncio.gather(
        *[_draft_pairs_for_doc(client, sem, doc_path, settings.LLM_MODEL) for doc_path in docs]
    )
    single_doc_rows = [row for batch in drafted_batches for row in batch]

    all_rows = (
        CURATED_CORE_ROWS
        + single_doc_rows
        + CURATED_MULTIHOP_ROWS
        + CURATED_SLANG_AND_NEGATION_ROWS
        + CURATED_OOD_ROWS
    )
    validated = validate_rows(all_rows)

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["question", "expected_answer", "expected_sources"])
        writer.writerows(validated)

    in_domain = sum(1 for _, _, src in validated if src)
    multi_hop = sum(1 for _, _, src in validated if "|" in src)
    ood = sum(1 for _, _, src in validated if not src)
    print(
        f"Saved {len(validated)} validated rows to {output_csv} "
        f"(in_domain={in_domain}, multi_hop={multi_hop}, ood={ood}, single_doc_drafted={len(single_doc_rows)})"
    )


def sync_curated_into_existing(output_csv: Path) -> None:
    """Merge updated curated rows onto existing CSV rows without re-calling LLM drafting."""
    existing_rows: list[tuple[str, str, str]] = []
    if output_csv.exists():
        with output_csv.open("r", encoding="utf-8", newline="") as handle:
            existing_rows = [
                (r["question"], r["expected_answer"], r["expected_sources"])
                for r in csv.DictReader(handle)
            ]

    all_rows = (
        existing_rows
        + CURATED_CORE_ROWS
        + CURATED_MULTIHOP_ROWS
        + CURATED_SLANG_AND_NEGATION_ROWS
        + CURATED_OOD_ROWS
    )
    validated = validate_rows(all_rows)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["question", "expected_answer", "expected_sources"])
        writer.writerows(validated)

    in_domain = sum(1 for _, _, src in validated if src)
    multi_hop = sum(1 for _, _, src in validated if "|" in src)
    ood = sum(1 for _, _, src in validated if not src)
    print(f"Synced {len(validated)} validated rows to {output_csv} (in_domain={in_domain}, multi_hop={multi_hop}, ood={ood})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build expanded RAG benchmark CSV")
    parser.add_argument("--output", type=Path, default=OUTPUT_CSV)
    parser.add_argument("--concurrency", type=int, default=6)
    parser.add_argument("--sync-curated", action="store_true", help="Merge curated rows without calling LLM")
    args = parser.parse_args()
    if args.sync_curated:
        sync_curated_into_existing(output_csv=args.output)
    else:
        asyncio.run(main_async(output_csv=args.output, concurrency=args.concurrency))
