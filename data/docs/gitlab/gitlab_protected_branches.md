<!-- Source: https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/user/project/repository/branches/protected.md -->
- Tier: Free, Premium, Ultimate
- Offering: GitLab.com, GitLab Self-Managed, GitLab Dedicated

> [!note]
> The **Protected branches** settings for projects will be removed. Configure protected branches from **Settings** > **Repository** > **Branch rules** instead.

Protected branches enforce specific permissions on branches in GitLab to ensure code stability
and quality. Protected branches:

- Control which users can merge and push code changes.
- Prevent accidental deletion of critical branches.
- Enforce code review and approval processes.
- Manage Code Owner approval requirements.
- Regulate force push permissions to maintain commit history.
- Control access through both the UI and the Protected branches API.

> [!note]
> The default branch for your repository is protected by default.
> For more information about default branch settings, see [default branch](default.md).

For information about how protection rules behave when a branch matches multiple rules or has
complex permission requirements, see [protection rules](protection_rules.md).

## Protect a branch

Configure protected branches for individual projects or for all projects in a group.

> [!note]
> Group rules can't be modified in a project, but a project maintainer can create
> a separate rule for the same branch name. When both rules apply to the same branch,
> GitLab evaluates all matching rules together and applies the most permissive result
> for most settings.
> For more information, see
> [rules across groups and projects](protection_rules.md#rules-across-groups-and-projects).

> [!note]
> When you protect a branch name or pattern, consider also protecting the same
> name or pattern for tags. Git allows branches and tags to share the same name, so
> protecting both ensures consistent access controls across all references.
> For more information, see [protected tags](../../protected_tags.md).

### In a project

Prerequisites:

- The Maintainer or Owner role, or a [custom role](../../../custom_roles/_index.md) with the
  `admin_protected_branch` permission.
- When granting a group **Allowed to merge** or **Allowed to push and merge** permissions
  on a protected branch, the project must be accessible and shared with the group.
  For more information, see [shared projects](../../members/sharing_projects_groups.md).

To protect a branch:

1. In the top bar, select **Search or go to** and find your project.
1. In the left sidebar, select **Settings** > **Repository**.
1. Expand **Branch rules**.
1. Select **Add branch rule** > **Branch name or pattern**.
1. From the dropdown list, search for and select the branch you want to protect.
1. To view the **Branch rule details** page, select **Create branch rule**.
1. From the **Protect branch** section, choose one of the following options:
   - From **Allowed to merge**, select **Edit**.
     1. Select the roles that can merge into this branch.
     1. Select **Save changes**.
   - From **Allowed to push and merge**, select **Edit**.
     1. Select the roles that can push to this branch.
     1. Optional. Search for and select **Deploy keys**.
     1. Select **Save changes**.

> [!note]
> In GitLab Premium and Ultimate, you can also add groups or individual users
> to **Allowed to merge** and **Allowed to push and merge**.

### In a group

- Tier: Premium, Ultimate
- Offering: GitLab.com, GitLab Self-Managed, GitLab Dedicated

Group owners can create protected branches for a group. These settings apply to all
projects in the group and can't be modified in a project.

Prerequisites:

- You must have the Owner role for the group.
- The group must be a top-level group. Subgroups are not supported.

To protect a branch for all projects in a group:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **Repository**.
1. Expand **Protected branches**.
1. Select **Add protected branch**.
1. In the **Branch** text box, enter the branch name or a [wildcard](#use-wildcard-rules) (`*`).
   Branch names and wildcards are case-sensitive.
1. From the **Allowed to merge** list, select a role that can merge into this branch.
1. From the **Allowed to push and merge** list, select a role that can push to this branch.
1. Select your preferences for **Allowed to force push** and **Require approval from code owners**.
1. Select **Protect**.

## Push and merge permissions

The **Allowed to merge** and **Allowed to push and merge** settings control different
aspects of branch protection:

| Setting                       | Purpose                                                                                                        | Behavior when every selection is cleared                           |
|-------------------------------|----------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------|
| **Allowed to merge**          | Controls who can merge changes through merge requests and create new protected branches through the UI and API | No one can merge (unless they have **Allowed to push and merge**). |
| **Allowed to push and merge** | Controls who can push directly to existing protected branches and merge through merge requests                 | No one can push.                                                   |

> [!note]
> **Allowed to push and merge** grants both push and merge capabilities.
> Users with this permission can merge through merge requests even without
> **Allowed to merge** permission.

When you select **No one** for either **Allowed to merge** or **Allowed to push and merge**, the UI
clears other role selections.
This behavior differs from the API, where you can set multiple access levels simultaneously.
For more information about API behavior, see the
[Protected branches API](../../../../api/protected_branches.md).

### Protection strategies by branch types

Different branch types require different protection levels based on their purpose and
security requirements.

For branches deployed to production environments:

- Set **Allowed to merge** to **Maintainers** only.
- Set **Allowed to push and merge** to **No one**.
- Enable **Require approval from code owners**.
- Consider requiring multiple approvals.

With this configuration, all changes require merge requests with maintainer approval.

For active development branches:

- Set **Allowed to merge** to **Developers + Maintainers**.
- Set **Allowed to push and merge** to **No one**.

With this configuration, developers can merge approved merge requests while requiring
all changes to go through code review.

> [!note]
> When you clear every selection in **Allowed to push and merge** on an existing rule, no one can push.
> When you create a branch rule, GitLab selects **Maintainers** for **Allowed to push and merge**.
> To prevent direct pushes, set **Allowed to push and merge** to **No one**.

### Permission combinations for Developer role

The following examples show what users with the Developer role can do with
different protection configurations:

| Allowed to merge         | Allowed to push and merge | Direct push | Merge through MR |
|--------------------------|---------------------------|-------------|------------------|
| No one                   | Developers + Maintainers  |  |       |
| Not configured           | Developers + Maintainers  |  |       |
| Developers + Maintainers | Not configured            |   |       |
| Not configured           | Not configured            |   |        |
| Maintainers              | Not configured            |   |        |
| Maintainers              | Maintainers               |   |        |
| Developers + Maintainers | Maintainers               |   |       |

## Default branch protection settings

Administrators can [set a default branch protection level](default.md#for-all-projects-in-an-instance)
in the **Admin** area.

## Use wildcard rules

When using wildcards, multiple rules can apply to a single branch.
If more than one rule applies to a branch, the most permissive rule controls
how the branch behaves. For merge controls to work properly, set
**Allowed to push and merge** to a broader set of users than **Allowed to merge**.

Prerequisites:

- The Maintainer or Owner role, or a custom role with the `admin_protected_branch` permission.

To protect multiple branches at the same time:

1. In the top bar, select **Search or go to** and find your project.
1. In the left sidebar, select **Settings** > **Repository**.
1. Expand **Branch rules**.
1. Select **Add branch rule** > **Branch name or pattern**.
1. From the dropdown list, type the branch name and a wildcard (`*`).
   Branch names and wildcards are case-sensitive. For example:

   | Wildcard protected branch | Matching branches                                      |
   |---------------------------|--------------------------------------------------------|
   | `*-stable`                | `production-stable`, `staging-stable`                  |
   | `production/*`            | `production/app-server`, `production/load-balancer`    |
   | `*gitlab*`                | `gitlab`, `gitlab/staging`, `master/gitlab/production` |

1. Select **Create wildcard**.
1. Select **Create branch rule**. You are directed to the **Branch rule details** page.
1. From the **Protect branch** section, choose one of the following options:
   - From **Allowed to merge**, select **Edit**.
     1. Select the roles that can merge into this branch.
     1. Select **Save changes**.
   - From **Allowed to push and merge**, select **Edit**.
     1. Select the roles that can merge into this branch.
     1. If desired, search to add **Deploy keys**.
     1. Select **Save changes**.
