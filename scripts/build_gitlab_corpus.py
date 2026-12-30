"""Fetch, clean, and verify curated GitLab product docs for Support Docs Copilot."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import time

import httpx

GITLAB_RAW_BASE = "https://gitlab.com/gitlab-org/gitlab/-/raw/master/"
OUTPUT_DIR = Path("data/docs/gitlab")

CURATED_DOCS: list[tuple[str, str]] = [
    # Account, Auth, MFA, Limits & Access
    ("doc/user/profile/personal_access_tokens.md", "gitlab_personal_access_tokens.md"),
    ("doc/user/profile/service_accounts.md", "gitlab_service_accounts.md"),
    ("doc/user/profile/active_sessions.md", "gitlab_active_sessions.md"),
    ("doc/user/profile/user_passwords.md", "gitlab_user_passwords.md"),
    ("doc/user/profile/notifications.md", "gitlab_notifications.md"),
    ("doc/user/profile/account/create_accounts.md", "gitlab_create_accounts.md"),
    ("doc/user/profile/account/delete_account.md", "gitlab_delete_account.md"),
    ("doc/user/profile/account/two_factor_authentication.md", "gitlab_two_factor_auth.md"),
    ("doc/user/profile/account/two_factor_authentication_troubleshooting.md", "gitlab_two_factor_auth_troubleshooting.md"),
    ("doc/user/free_push_limit.md", "gitlab_free_push_limit.md"),
    ("doc/user/free_user_limit.md", "gitlab_free_user_limit.md"),
    ("doc/user/read_only_namespaces.md", "gitlab_read_only_namespaces.md"),
    ("doc/user/reserved_names.md", "gitlab_reserved_names.md"),
    ("doc/user/public_access.md", "gitlab_public_access.md"),
    ("doc/user/permissions.md", "gitlab_permissions.md"),
    # Groups, SAML SSO, SCIM & Custom Roles
    ("doc/user/group/access_and_permissions.md", "gitlab_group_access_permissions.md"),
    ("doc/user/group/manage.md", "gitlab_group_manage.md"),
    ("doc/user/group/ssh_certificates.md", "gitlab_group_ssh_certificates.md"),
    ("doc/user/group/troubleshooting.md", "gitlab_group_troubleshooting.md"),
    ("doc/user/group/saml_sso/_index.md", "gitlab_saml_sso.md"),
    ("doc/user/group/saml_sso/group_sync.md", "gitlab_saml_group_sync.md"),
    ("doc/user/group/saml_sso/scim_setup.md", "gitlab_scim_setup.md"),
    ("doc/user/group/saml_sso/troubleshooting_scim.md", "gitlab_scim_troubleshooting.md"),
    ("doc/user/custom_roles/_index.md", "gitlab_custom_roles.md"),
    # Projects, Tokens, Deploy Keys, Import/Export & Repositories
    ("doc/user/project/settings/project_access_tokens.md", "gitlab_project_access_tokens.md"),
    ("doc/user/project/settings/import_export.md", "gitlab_project_import_export.md"),
    ("doc/user/project/settings/import_export_troubleshooting.md", "gitlab_import_export_troubleshooting.md"),
    ("doc/user/project/deploy_keys/_index.md", "gitlab_deploy_keys.md"),
    ("doc/user/project/deploy_tokens/_index.md", "gitlab_deploy_tokens.md"),
    ("doc/user/project/members/sharing_projects_groups.md", "gitlab_sharing_projects_groups.md"),
    ("doc/user/project/repository/branches/default.md", "gitlab_default_branch.md"),
    ("doc/user/project/repository/branches/protected.md", "gitlab_protected_branches.md"),
    ("doc/user/project/repository/branches/branch_rules.md", "gitlab_branch_rules.md"),
    ("doc/user/project/protected_tags.md", "gitlab_protected_tags.md"),
    ("doc/user/project/repository/push_rules.md", "gitlab_push_rules.md"),
    ("doc/user/project/repository/repository_size.md", "gitlab_repository_size.md"),
    ("doc/user/project/repository/forking_workflow.md", "gitlab_forking_workflow.md"),
    ("doc/user/project/file_lock.md", "gitlab_file_locks.md"),
    ("doc/user/project/codeowners/_index.md", "gitlab_codeowners.md"),
    # Merge Requests, Issue Workflows, Webhooks & Integrations
    ("doc/user/project/merge_requests/auto_merge.md", "gitlab_merge_request_auto_merge.md"),
    ("doc/user/project/merge_requests/squash_and_merge.md", "gitlab_squash_and_merge.md"),
    ("doc/user/project/merge_requests/conflicts.md", "gitlab_merge_conflicts.md"),
    ("doc/user/project/merge_requests/drafts.md", "gitlab_merge_request_drafts.md"),
    ("doc/user/project/merge_requests/cherry_pick_changes.md", "gitlab_cherry_pick_changes.md"),
    ("doc/user/project/merge_requests/revert_changes.md", "gitlab_revert_changes.md"),
    ("doc/user/project/merge_requests/merge_request_troubleshooting.md", "gitlab_merge_request_troubleshooting.md"),
    ("doc/user/project/labels.md", "gitlab_labels.md"),
    ("doc/user/project/time_tracking.md", "gitlab_time_tracking.md"),
    ("doc/user/project/integrations/webhooks.md", "gitlab_webhooks.md"),
    ("doc/user/project/integrations/webhooks_troubleshooting.md", "gitlab_webhooks_troubleshooting.md"),
    ("doc/user/project/integrations/gitlab_slack_application.md", "gitlab_slack_integration.md"),
    # CI/CD, Runners, Packages, Container Registry & Compliance
    ("doc/ci/caching/_index.md", "gitlab_ci_caching.md"),
    ("doc/ci/debugging.md", "gitlab_ci_debugging.md"),
    ("doc/ci/variables/_index.md", "gitlab_ci_variables.md"),
    ("doc/ci/variables/dotenv_variables.md", "gitlab_ci_dotenv_variables.md"),
    ("doc/ci/variables/where_variables_can_be_used.md", "gitlab_ci_variables_scope.md"),
    ("doc/ci/runners/runners_scope.md", "gitlab_runners_scope.md"),
    ("doc/user/packages/package_registry/supported_functionality.md", "gitlab_package_registry_supported.md"),
    ("doc/user/packages/container_registry/authenticate_with_container_registry.md", "gitlab_container_registry_auth.md"),
    ("doc/user/packages/container_registry/troubleshoot_container_registry.md", "gitlab_container_registry_troubleshooting.md"),
    ("doc/user/compliance/audit_events.md", "gitlab_audit_events.md"),
    ("doc/user/compliance/audit_event_streaming.md", "gitlab_audit_event_streaming.md"),
]


def clean_gitlab_markdown(raw_text: str, source_url: str, max_chars: int = 16000) -> str:
    """Strip frontmatter, Hugo shortcodes, version history blocks, and noisy markup."""
    text = raw_text.replace("\r\n", "\n")

    # Strip YAML frontmatter at top of file
    if text.startswith("---\n"):
        end_idx = text.find("\n---\n", 4)
        if end_idx != -1:
            text = text[end_idx + 5 :]

    # Remove {{< history >}} ... {{< /history >}} changelog blocks
    text = re.sub(r"\{\{<\s*history\s*>\}\}.*?\{\{<\s*/history\s*>\}\}", "", text, flags=re.DOTALL)

    # Convert GitLab UI shortcodes {{< ui text="Group|Label" >}} -> **Label**
    text = re.sub(
        r'\{\{<\s*(?:external-)?ui\s+text="(?:[^"|]+\|)?([^"]+)"\s*>\}\}',
        r"**\1**",
        text,
    )

    # Remove remaining Hugo shortcodes like {{< alert ... >}}, {{< /alert >}}, {{< tabs >}}, {{< icon ... >}}
    text = re.sub(r"\{\{<\s*/?(?:alert|details|tabs|tab|yes|no|icon)[^>]*>\}\}", "", text)

    # Remove HTML comments
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)

    # Remove Kramdown attribute lines e.g. {: .class} or {#id}
    text = re.sub(r"^\s*\{:[^}]+\}\s*$", "", text, flags=re.MULTILINE)

    # Remove markdown image references to local img/ assets that won't render offline
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)

    # Clean excessive whitespace
    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    # Bound oversized reference docs cleanly at a section/paragraph boundary to stay t2.micro friendly
    if len(text) > max_chars:
        cutoff = text.rfind("\n## ", 0, max_chars)
        if cutoff < max_chars // 2:
            cutoff = text.rfind("\n\n", 0, max_chars)
        if cutoff > 0:
            text = text[:cutoff].rstrip() + "\n"

    return f"<!-- Source: {source_url} -->\n{text}\n"


def clean_local_corpus(output_dir: Path = OUTPUT_DIR, max_chars: int = 16000) -> int:
    """Re-apply markdown cleanup cleanly to existing files in output_dir without network."""
    count = 0
    for path in sorted(output_dir.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        first_line, _, rest = raw.partition("\n")
        match = re.match(r"<!-- Source:\s*(\S+)\s*-->", first_line.strip())
        source_url = match.group(1) if match else path.name
        body = rest if match else raw
        cleaned = clean_gitlab_markdown(body, source_url=source_url, max_chars=max_chars)
        path.write_text(cleaned, encoding="utf-8")
        count += 1
    return count


def fetch_corpus(output_dir: Path = OUTPUT_DIR, max_chars: int = 16000, force: bool = False) -> list[dict]:
    output_dir.mkdir(parents=True, exist_ok=True)
    results = []
    headers = {"User-Agent": "SupportDocsCopilot-CorpusBuilder/1.0"}
    with httpx.Client(timeout=20.0, follow_redirects=True, headers=headers) as client:
        for repo_path, local_name in CURATED_DOCS:
            target = output_dir / local_name
            if not force and target.exists() and target.stat().st_size > 100:
                results.append({"file": local_name, "bytes": target.stat().st_size, "repo_path": repo_path})
                continue

            url = f"{GITLAB_RAW_BASE}{repo_path}"
            resp = None
            for attempt in range(4):
                resp = client.get(url)
                if resp.status_code == 429:
                    wait_s = int(resp.headers.get("Retry-After", str(10 * (attempt + 1))))
                    wait_s = min(max(wait_s, 5), 65)
                    print(f"Rate limited (429) on {repo_path}; waiting {wait_s}s...")
                    time.sleep(wait_s)
                    continue
                break

            if resp is None or resp.status_code != 200:
                code = resp.status_code if resp is not None else "ERR"
                print(f"SKIP ({code}): {repo_path}")
                continue
            cleaned = clean_gitlab_markdown(resp.text, url, max_chars=max_chars)
            target.write_text(cleaned, encoding="utf-8")
            results.append({"file": local_name, "bytes": len(cleaned.encode("utf-8")), "repo_path": repo_path})
            time.sleep(1.1)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fetch curated GitLab Markdown docs")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--max-chars", type=int, default=16000)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--clean-local", action="store_true")
    args = parser.parse_args()

    if args.clean_local:
        cleaned_count = clean_local_corpus(output_dir=args.output_dir, max_chars=args.max_chars)
        print(f"Cleaned {cleaned_count} existing docs in {args.output_dir}")
    else:
        fetched = fetch_corpus(output_dir=args.output_dir, max_chars=args.max_chars, force=args.force)
        total_kb = sum(r["bytes"] for r in fetched) / 1024
        print(f"Fetched {len(fetched)} / {len(CURATED_DOCS)} docs ({total_kb:.1f} KB total) into {args.output_dir}")
