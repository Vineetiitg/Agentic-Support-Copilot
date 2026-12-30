<!-- Source: https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/user/group/manage.md -->
Use groups to manage one or more related projects at the same time.

> [!note]
> On GitLab Self-Managed, if you want to see an overview of your entire organization, you should create one top-level group.
> For more information about efforts to create an organization view of all groups,
> [see epic 9265](https://gitlab.com/groups/gitlab-org/-/work_items/9265).
> A top-level group offers insights in your entire organization through a complete
> [Security Dashboard and Center](../application_security/security_dashboard/_index.md),
> [Vulnerability report](../application_security/vulnerability_report/_index.md),
> [compliance center](../compliance/compliance_center/_index.md), and
> [value stream analytics](value_stream_analytics/_index.md).

## Add a group README

You can add a README file to provide information about your team and invite users to contribute to your projects.
The README displays on the group overview page. All group members can view and edit the README.

Prerequisites:

- To create the README from the group settings, you must have the Owner role for the group.

To add a group README:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **General**.
1. In the **Group README** section, select **Add README**. This action creates a new project `gitlab-profile` that contains the `README.md` file.
1. On the prompt for creating a README, select **Create and add README**. You're redirected to the Web IDE, where a README file is created.
1. In the Web IDE, edit and commit the `README.md` file.

## Change the Owner of a group

You can change the Owner of a group. Each group must always have at least one
human member with the Owner role. Internal users ("bots") and service accounts cannot be the only Owner of a group.

GitLab does not remove the last Owner of a group. SAML group sync also does not lower the role of the last Owner.
For more information, see [Automatic member removal](saml_sso/group_sync.md#automatic-member-removal).

- As an administrator:
  1. In the top bar, select **Search or go to** and find your group.
  1. Select **Manage** > **Members**.
  1. Give a different member the Owner role.
  1. Refresh the page. You can now remove the Owner role from the original Owner.
- As the current group's Owner:
  1. In the top bar, select **Search or go to** and find your group.
  1. Select **Manage** > **Members**.
  1. Give a different member the Owner role.
  1. Have the new Owner sign in and remove the Owner role from you.

## Change a group's path

Changing a group's path (group URL) can have unintended side effects. Read how redirects behave
for [projects](../project/repository/_index.md#repository-path-changes)
and in the [API](../../api/rest/_index.md#redirects)
before you proceed.

If you are changing the path so it can be claimed by another group or user,
you must rename the group too. Both names and paths must
be unique.

To retain ownership of the original namespace and protect the URL redirects,
create a new group and transfer projects to it instead.

To change your group path (group URL):

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **General**.
1. Expand the **Advanced** section.
1. Under **Change group URL**, enter a new name.
1. Select **Change group URL**.

> [!warning]
> You cannot change the path of a namespace that contains a
> project with [container registry](../packages/container_registry/_index.md) tags,
> because the project cannot be moved.
>
> You cannot change the path of a top-level group if any project in the group or its subgroups
> contains npm packages scoped to the group path, such as `@my-org/package-name`
> for a group with the path `my-org`.
>
> To ensure that groups with thousands of subgroups get processed correctly, you should test the path change in a test environment.
> Consider increasing the [Puma worker timeout](../../administration/operations/puma.md#change-the-worker-timeout) temporarily.
> For more information about our solution to mitigate this timeout risk, see [issue 432065](https://gitlab.com/gitlab-org/gitlab/-/issues/432065).

## Change the default branch protection of a group

The administrator of a GitLab instance can configure default branch protections for
[all projects in an instance](../project/repository/branches/default.md#for-all-projects-in-an-instance).
Groups in that instance inherit the branch protection set at the global level. Group owners can
[override the instance settings](../project/repository/branches/default.md#for-all-projects-in-a-group)
for projects in a group. In [GitLab Premium or Ultimate](https://about.gitlab.com/pricing/), the administrator
of the instance can disable this privilege.

## Use a custom name for the initial branch

When you create a new project in GitLab, a default branch is created with the
first push. The group Owner can
[customize the initial branch](../project/repository/branches/default.md#change-the-default-branch-name-for-new-projects-in-a-group)
for the group's projects to meet your group's needs.

## Archive a group

Archive a group and all of its subgroups and projects. When archived, a group and its contents become read-only, and group data is preserved for future reference.

Additionally, archived groups:

- Display an `Archived` badge on the group page
- Appear in the **Inactive** tab on the **Your work** page, and **Explore** page
- Cannot be transferred to another namespace
- Cannot have webhooks added or edited, integrations changed, or the visibility changed
- Can still have webhooks deleted and integrations turned off with the API

### Known limitations

Issues from archived groups will continue to appear on issue boards until [issue 585677](https://gitlab.com/gitlab-org/gitlab/-/work_items/585677) is resolved.

Prerequisites:

- You must be an administrator or have the Owner role for the group.

To archive a group:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **General**.
1. Expand **Advanced**.
1. In the **Archive group** section, select **Archive**.

> [!note]
> Archiving a group automatically archives all its subgroups and projects. Individual subgroups or projects within an archived group cannot be unarchived separately.

To archive a group from the **Your work** list view directly:

1. In the top bar, select **Search or go to**.
1. Select **View all my groups**.
1. In the **Member** tab, find the group you want to archive and select ().
1. Select **Archive**.

This action is also available on other list pages.

### Unarchive a group

Unarchive a group and all of its subgroups and projects. When you unarchive a group:

- Read-only restrictions are removed from the group and its contents.
- The group and its subgroups and projects return to the **Active** or **Member** tabs in group lists.

Prerequisites:

- You must be an administrator or have the Owner role for the group.

To unarchive a group:

1. Find the archived group.
   1. In the top bar, select **Search or go to**.
   1. Select **View all my groups**.
   1. In the **Inactive** tab, select your group.
1. In the left sidebar, select **Settings** > **General**.
1. Under **Advanced**, select **Expand**.
1. In the **Unarchive group** section, select **Unarchive**.

To unarchive a group from the **Your work** list view directly:

1. In the top bar, select **Search or go to**.
1. Select **View all my groups**.
1. In the **Inactive** tab, find the group you want to unarchive and select ().
1. Select **Unarchive**.

This action is also available on other list pages.

## Transfer a group

Transfer a group to move it from one location to another in the same GitLab instance. You can:

- Transfer a subgroup to a different parent group.
- Convert a top-level group into a subgroup.
- Convert a subgroup into a top-level group.

> [!warning]
> When you convert a top-level group into a subgroup, GitLab deletes the group's [security configuration profiles](../application_security/configuration/security_configuration_profiles.md#profiles-and-transfers), including custom profiles.

Prerequisites:

- The Owner role for the source and destination groups.
- Enable subgroup creation in the destination group (if applicable).

> [!note]
> You cannot transfer a group if it's archived or pending deletion.

To transfer a group:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **General**.
1. Expand the **Advanced** section.
1. Select **Transfer group**.
1. From the dropdown list, select the group.
1. Select **Transfer group**.

After you confirm the transfer:

- The group is transferred asynchronously.
- If the transfer succeeds, a confirmation email is sent to users with the Owner or Maintainer role.
- If the transfer fails, no email is sent. The user who started the transfer gets a to-do item with the reason for the failure.
- The old group URL is redirected to the new group URL. Refresh the page to see the new group URL. For large groups, you must wait until the transfer completes before you can view the group under the destination namespace.

After you transfer a group, make sure you:

- Update local repository remotes to new URLs.
- Verify group member access and permissions.
- Update package configurations if necessary.
- Test CI/CD pipelines and integrations.

If you need to copy a group to a different GitLab instance,
[migrate the group by direct transfer](import/_index.md).

### What data gets transferred

A group transfer includes:

- All subgroups and projects with the group
- Explicit group memberships and roles
- Group settings and configurations

Labels from former parent groups are copied into the projects that use them.
The copies are project labels with the same descriptions.
Any user who can view the project can view them, even without access to the former parent group.
If the destination hierarchy has a label with the same title, the project uses that label instead.

### Known issues

When transferring a group, keep the
following restrictions in mind.

Membership restrictions:

- Inherited memberships are lost. Only direct group members are transferred.
- If a group Owner has an inherited membership, the user that transfers the group
  becomes the new Owner.

Visibility and access restrictions:

- If a destination parent group has lower visibility, the visibility settings of all subgroups and projects
  are adjusted to match the visibility of the destination parent group.
- Repository URLs change. You must update your local repositories to point to the new location. For more information, see [Repository page changes](../project/repository/_index.md#repository-path-changes).

Package and container registry restrictions:

- Transfers fail if the destination group is a top-level group where npm packages that follow the [npm naming convention](../packages/npm_registry/_index.md#naming-convention) exist in any of the projects in the group, or in any of its subgroups.
- Existing packages that use a group endpoint must be updated per the package's steps for setting up the group-level endpoint.
- Existing package names must be updated if the package uses an instance-level endpoint and the group was moved to another top-level group.

Subscription restrictions:

- Top-level groups that have a subscription on GitLab.com cannot be transferred. To make the transfer possible, the top-level group's subscription must be removed first. Then, the top-level group can be transferred as a subgroup to another top-level group.

Secrets Manager restrictions:

> [!warning]
> If you transfer the group to a different top-level group, or convert it to a top-level group,
> all secrets in GitLab Secrets Manager for the group, its subgroups, and its projects are
> [permanently deleted during the transfer](../../ci/secrets/secrets_manager/_index.md#transfer-of-a-project-or-group).
> A transfer inside the same top-level group keeps the secrets.

## Disable email notifications

You can disable all email notifications related to the group, which includes its subgroups and projects.

To disable email notifications:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **General**.
1. Expand the **Permissions and group features** section.
1. Clear the **Enable email notifications** checkbox.

### Disable diff previews in email notifications

When you comment on code in a merge request, GitLab
includes a few lines of the diff in the email notification to participants.
Some organizational policies treat email as a less secure system, or might not
control their own infrastructure for email. This can present risks to IP or
access control of source code.

Prerequisites:

- You must have the Owner role for the group.

To disable diff previews for all projects in a group:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **General**.
1. Expand **Permissions and group features**.
1. Clear **Include diff previews**.
1. Select **Save changes**.

## Expiry emails for group and project access tokens

The following group and project members receive notification emails about access tokens that are expiring soon:

- For group access tokens:
  - Members with the Owner role.
  - In GitLab 17.7 and later, members who inherit the Owner role for the group, if that group or its parent group has the appropriate setting configured.
- For project access tokens:
  - Members of the project with the Maintainer or Owner role.
  - In GitLab 17.7 and later, project members who have inherited the Maintainer or Owner role due to the project belonging to a group, if that group or its parent group has the appropriate setting configured.

You can enable notifications to inherited members of a group:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **General**.
1. Expand **Permissions and group features**.
1. Under **Expiry notification emails about group and project access tokens within this group should be sent to:**, select **All direct and inherited members of the group or project**.
1. Optional. Check the **Enforce for all subgroups** checkbox.
1. Select **Save changes**.

For more information, see:

- For groups, the [group access tokens documentation](settings/group_access_tokens.md#group-access-token-expiry-emails).
- For projects, the [project access tokens documentation](../project/settings/project_access_tokens.md#project-access-token-expiry-emails).

## Add additional webhook triggers for group access token expiration

GitLab sends multiple [expiry emails](settings/group_access_tokens.md#group-access-token-expiry-emails)
and triggers a related [webhook](../project/integrations/webhook_events.md#project-and-group-access-token-events)
before a group token expires. By default, these webhooks trigger 7 days before a token expires.

To configure these webhooks to also trigger 60 days and 30 days before a token expires:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **General**.
1. Expand the **Permissions and group features** section.
1. Select the **Add additional webhook triggers for group access token expiration** checkbox.
1. Select **Save changes**.
