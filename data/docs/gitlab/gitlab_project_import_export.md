<!-- Source: https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/user/project/settings/import_export.md -->
- Tier: Free, Premium, Ultimate
- Offering: GitLab.com, GitLab Self-Managed, GitLab Dedicated

File exports give you a portable package of your GitLab data that works in offline environments.
This migration method preserves most project data, including
repositories, issues, merge requests, and comments.

Use file exports to:

- Migrate between offline environments.
- Move specific projects without their entire group structure.

[Direct transfer](../../group/import/_index.md) remains the recommended migration method for most situations.

> [!note]
> You should not use project export files to back up your data.
> Using project export files for backups does not always work, and not all items are exported.

## Known issues

- Due to a known issue, you might encounter a
  `PG::QueryCanceled: ERROR: canceling statement due to statement timeout` error.
  For more information, see the
  [troubleshooting documentation](import_export_troubleshooting.md#error-pgquerycanceled-error-canceling-statement-due-to-statement-timeout).
- In GitLab 17.0, 17.1, and 17.2, imported epics and work items are mapped
  to the importing user rather than the original author.
- For merge requests, only the latest diff is preserved during import or export.
  After importing or exporting a project, only the latest diff version and the latest pipeline in merge requests are visible.
- Imported milestones with titles [matching existing milestones](../milestones/_index.md#milestone-title-rules) within the
  destination namespace will have titles updated upon import. The new title will be appended with a unique suffix. For example, `18.0` will become `18.0
  (imported-3d-1770206299)`. To avoid this, rename the milestone in the source group or project before initiating a direct transfer.

## Migrate projects by uploading an export file

Existing projects can be exported to a file and
then imported into another GitLab instance.

### Preserving user contributions

The requirements for preserving user contributions depend on whether you're migrating to GitLab.com
or to a GitLab Self-Managed instance.

#### When migrating from GitLab Self-Managed to GitLab.com

When migrating projects by using file exports, an administrator's access token is required for user contributions to map correctly.

Therefore, user contributions don't map correctly when importing file exports from a GitLab Self-Managed instance to GitLab.com,
except for [enterprise users of the top-level group](#map-enterprise-users-on-gitlabcom).
Instead, all GitLab user associations (such as comment author) are changed to the user importing the project. To preserve
contribution history, do one of the following:

- [Migrate by using direct transfer](../../group/import/_index.md).
- Consider engaging Professional Services. For more information, see the
  [Professional Services catalog](https://about.gitlab.com/professional-services/catalog/).

#### Map enterprise users on GitLab.com

- Tier: Premium, Ultimate
- Offering: GitLab.com

> [!flag]
> The availability of this feature is controlled by a feature flag.
> For more information, see the history.

On GitLab.com, an Owner of a top-level group with a [verified domain](../../enterprise_user/_index.md#manage-group-domains)
can keep the memberships and contributions of enterprise users when importing file exports into that group or its
subgroups, without an administrator.
Exported members who are [enterprise users](../../enterprise_user/_index.md) of that top-level group
are added as members, and their contributions are mapped to them.
All other users and their contributions are mapped to the user importing the file.

To map an enterprise user:

- The user's public email on the source instance must match their primary email on GitLab.com.
  If users can't set a public email on the source instance, you can add their emails to the export file instead.
  For more information, see [edit project export files](#edit-project-export-files).
- The user must be active or deactivated. Blocked, banned, and pending approval users are not mapped.
- The user must not be a bot or service account.
- You must have the Owner role for the top-level group as a direct member.
- You must import into an existing top-level group or one of its subgroups. A new top-level group has no enterprise users.

[Custom roles](../../custom_roles/_index.md) from the source instance are not imported,
including custom roles that do not use a seat.
Members with a custom role get its base role instead, and seat checks use the base role.

In the following cases, contributions are still mapped to the enterprise users, but none of them are added as members:

- You import a project into a group that has the [**Users cannot be added to projects in this group**](../../group/access_and_permissions.md#prevent-members-from-being-added-to-projects-in-a-group)
  setting turned on.
- [Restricted access](../../../subscriptions/manage_seats.md#restricted-access) is turned on, and
  the new billable members would exceed the seats in your subscription.

After the import, add these users as members.

#### When migrating to GitLab Self-Managed

To ensure GitLab maps users and their contributions correctly:

- The owner of the project's top-level group should export the project so that the information of all members (direct
  and inherited) with access to the project can be included in the exported file. Project maintainers and owners can
  initiate the project export. However, only direct members of a project are then exported.
- An administrator must perform the import.
- Required users must exist on the destination GitLab instance. An administrator can create confirmed users either in
  bulk in a Rails console or one by one in the UI.
- Users must [set a public email in their profiles](../../profile/_index.md#set-your-public-email) on the source GitLab
  instance that matches their confirmed primary email address on the destination GitLab instance. You can also manually add users'
  public emails by [editing project export files](#edit-project-export-files).
- [In GitLab 18.4 and later](https://gitlab.com/gitlab-org/gitlab/-/issues/559224), when you create
  direct memberships while importing a project directly into an existing group, the
  [**Users cannot be added to projects in this group** setting](../../group/access_and_permissions.md#prevent-members-from-being-added-to-projects-in-a-group) is respected.

When the email of an existing user matches the email of an imported user, that user is added as a
[direct member](../members/_index.md) to the imported project.

If any of the previous conditions are not met, user contributions are not mapped correctly. Instead, all GitLab user
associations are changed to the user who performed the import. That user becomes an author of merge requests created by
other users. Supplementary comments mentioning original authors are:

- Added for comments, merge request approvals, linked tasks, and items.
- Not added for the merge request or issue creator, added or removed labels, and merged-by information.

### Edit project export files

You can add or remove data from export files. For example, you can:

- Manually add users' public emails to the `project_members.ndjson` file. Set `public_email` in each member's `user`
  object. For group exports, members are in the `tree/groups/<group_id>/members.ndjson` file.
- Trim CI pipelines by removing lines from the `ci_pipelines.ndjson` file.

To edit a project export file:

1. Extract the exported `.tar.gz` file.
1. Edit the appropriate file. For example, `tree/project/project_members.ndjson`.
1. Compress the files back to a `.tar.gz` file.

You can also make sure that all members were exported by checking the `project_members.ndjson` file.

### Compatibility

Project file exports are in NDJSON format.

You can import project file exports that were exported from a version of GitLab up to two
[minor](../../../policy/maintenance.md#versioning) versions behind.

For example:

| Destination version | Compatible source versions |
|:--------------------|:---------------------------|
| 13.0                | 13.0, 12.10, 12.9          |
| 13.1                | 13.1, 13.0, 12.10          |

### Configure file exports as an import source

- Offering: GitLab Self-Managed, GitLab Dedicated

Before you can migrate projects on GitLab Self-Managed using file exports, GitLab administrators must:

1. [Enable file exports](../../../administration/settings/import_and_export_settings.md#enable-project-export) on the source
   instance.
1. Enable file exports as an import source for the destination instance. On GitLab.com, file exports are already enabled
   as an import source.

To enable file exports as an import source for the destination instance:

1. In the upper-right corner, select **Admin**.
1. In the left sidebar, select **Settings** > **General**.
1. Expand **Import and export settings**.
1. Scroll to **Import sources**.
1. Select the **GitLab export** checkbox.

### Between CE and EE

You can export projects from the Community Edition to the Enterprise Edition
and vice versa, assuming [compatibility](#compatibility) is met.

If you're exporting a project from the Enterprise Edition to the Community Edition, you might lose
data that is retained only in the Enterprise Edition. For more information, see
[reverting from EE to CE](../../../update/convert_to_ee/revert.md).

### Export a project and its data

Before you can import a project, you must export it.

Prerequisites:

- Review the list of [items that are exported](#project-items-that-are-exported). Not all items are exported.
- You must have the Maintainer or Owner role for the project.
- For significantly improved performance for repositories with a large number of Git references, use GitLab 18.0 or later. For more information, see our
  [blog post about decreasing GitLab repository backup times](https://about.gitlab.com/blog/how-we-decreased-gitlab-repo-backup-times-from-48-hours-to-41-minutes/).

To export a project and its data, follow these steps:

1. In the top bar, select **Search or go to** and find your project.
1. In the left sidebar, select **Settings** > **General**.
1. Expand **Advanced**.
1. Select **Export project**.
1. After the export is generated, you can:
   - Follow a link contained in an email that you should receive.
   - Refresh the project settings page and in the **Export project** area, select **Download export**.

To leave out data such as issues, merge requests, or uploads, use `excluded_relations` in the
[project export API](../../../api/project_import_export.md#exclude-relations-from-a-project-export).
You cannot exclude relations when you export from the UI.

The export is generated in your configured `shared_path`
(by default, in `<shared_path>/tmp/gitlab_exports`), and then either:

- Moved to your configured `uploads_directory`.
- Uploaded to object storage.

Every 24 hours, a worker deletes these export files.

On GitLab instances with separate Sidekiq, Gitaly, and GitLab application (Rails) nodes,
the directory specified in the
[`shared_path`](https://gitlab.com/gitlab-org/omnibus-gitlab/-/blob/b350e3cd5b06a94adb463ece4d41b9f3df6ab282/files/gitlab-config-template/gitlab.rb.template#L731)
setting must be available to all nodes.

GitLab exports each project relation, such as issues, merge requests, and LFS objects, as a separate archive.
To merge the archives, Sidekiq copies or downloads each archive in turn.
Sidekiq extracts each archive in the operating system temporary directory, not in `shared_path`.
The [`TMPDIR`](https://docs.gitlab.com/omnibus/settings/environment-variables/#tmpdir) environment variable sets this directory, which defaults to `/tmp`.
The temporary directory on your Sidekiq nodes must have enough free space for the largest relation archive
and its extracted contents.
A separate setting for this directory is proposed in [issue 599256](https://gitlab.com/gitlab-org/gitlab/-/work_items/599256).

#### Project items that are exported

Exported project items depend on the version of GitLab you use. To determine if a
specific project item is exported:

1. Check the [`exporters` array](https://gitlab.com/gitlab-org/gitlab/-/blob/b819a6aa6d53573980dd9ee4a1bfe597d69e88e5/app/services/projects/import_export/export_service.rb#L24).
1. Check the [`project/import_export.yml`](https://gitlab.com/gitlab-org/gitlab/-/blob/master/lib/gitlab/import_export/project/import_export.yml)
   file for projects for your GitLab version. For example, <https://gitlab.com/gitlab-org/gitlab/-/blob/19-2-stable-ee/lib/gitlab/import_export/project/import_export.yml> for GitLab 19.2.

For a quick overview, items that are exported include:

- Project and wiki repositories
- Project uploads
- Project configuration, excluding integrations
- Issues
  - Issue comments
  - Issue iterations
  - Issue resource state events
  - Issue resource milestone events
  - Issue resource iteration events

  > [!note]
  > Iterations and iteration cadences are not created on import. An issue keeps its iteration only if the
  > destination group or one of its ancestors has an iteration cadence with the same title, and that cadence has an
  > iteration with the same internal ID, start date, and due date. Otherwise, the issue is imported without the iteration.

- Merge requests
  - Merge request diffs
  - Merge request comments
  - Merge request resource state events
  - Merge request multiple assignees
  - Merge request reviewers
  - Merge request approvers
- Commit comments
- Labels
- Milestones
- Snippets
- Releases
- Time tracking and other project entities
- Design management files and data
- LFS objects
- Issue boards
- CI/CD pipelines (archived)
- Pipeline schedules (inactive and assigned to the user who initiated the import)
- Protected branches and tags
- Push rules
- Emoji reactions

  > [!note]
  > Emoji reactions that use custom emoji are imported only if a custom emoji with the same name exists on the
  > destination. Reactions that reference a custom emoji missing from the destination are skipped.

- Direct project members
  (if you have the Maintainer or Owner role for the exported project's group)
- Inherited project members as direct project members
  (if you have the Owner role for the exported project's group or administrator access to the instance)
- Some merge request approval rules:
  - [Approvals for protected branches](../merge_requests/approvals/rules.md#approvals-for-protected-branches)
  - [Eligible approvers](../merge_requests/approvals/rules.md#eligible-approvers)
- Vulnerability report ([introduced](https://gitlab.com/gitlab-org/gitlab/-/issues/501466) in GitLab 17.7)

#### Project items that are not exported

Items that are not exported include:

- [Child pipeline history](https://gitlab.com/gitlab-org/gitlab/-/issues/221088)
- Pipeline triggers
- CI/CD job traces and artifacts
- Package and container registry images
- CI/CD variables
- CI/CD job token allowlist
- Webhooks
- Any encrypted tokens
- [Number of required approvals](https://gitlab.com/gitlab-org/gitlab/-/issues/221087)
- Repository size limits
- Deploy keys allowed to push to protected branches
- Secure files
- [Activity logs for Git-related events](https://gitlab.com/gitlab-org/gitlab/-/issues/214700) (for example, pushing and creating tags)
- Security policies associated with your project
- Links between issues and linked items
- Links to related merge requests
- Pipeline schedule variables

### Import a project and its data

You can import a project and its data. The amount of data you can import depends on the maximum import file size:

- On GitLab Self-Managed, administrators can
  [set maximum import file size](#set-maximum-import-file-size).
- On GitLab.com, the value is [set to 5 GB](../../gitlab_com/_index.md#account-and-limit-settings).
