<!-- Source: https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/user/permissions.md -->
- Tier: Free, Premium, Ultimate
- Offering: GitLab.com, GitLab Self-Managed, GitLab Dedicated

Roles define a user's permissions in a group or project.

Users with [administrator access](../administration/_index.md) have all permissions and can
perform any action.

## Roles

When you add a user to a group or project, you assign them a role.
The role determines their permissions. Assign either a [default role](#default-roles)
or a [custom role](custom_roles/_index.md).

A user can have different roles for each group and project. Users always retain the
permissions for their highest role. For example, if a user has:

- The Maintainer role for a parent group
- The Developer role for a project in that group

The user inherits the permissions for their Maintainer role in the project.

To view assigned roles, go to the **Members** page for a
[group](group/_index.md#view-group-members) or
[project](project/members/_index.md#view-project-members).

### Default roles

Roles are ordered from the fewest permissions to the most.
The Guest, Reporter, Developer, Maintainer, and Owner roles are cumulative, so each role
includes most of the permissions of the roles before it. The Planner and Security Manager roles are
specialized for planning and security work, so they do not include all the permissions of the other roles. To
confirm whether a role has a specific permission, check the relevant table.

The following default roles are available:

| Role             | Description |
| ---------------- | ----------- |
| Minimal Access   | View limited group information without access to projects. For more information, see [users with Minimal Access](#users-with-minimal-access). |
| Guest            | View and comment on issues and epics. Cannot push code or access repository. This role applies to [private and internal projects](public_access.md) only. |
| Planner          | Create and manage issues, epics, milestones, and iterations. Focused on project planning and tracking with the ability to view and collaborate on code changes. |
| Reporter         | View code, create issues, and generate reports. Cannot push code or manage protected branches. |
| Security Manager | View and manage security vulnerabilities, compliance configurations, and audit events. Focused on security operations without code push access. |
| Developer        | Push code to non-protected branches, create merge requests, and run CI/CD pipelines. Cannot manage project settings. |
| Maintainer       | Manage branches, merge requests, CI/CD settings, and project members. Cannot delete the project. |
| Owner            | Full control over the project or group, including deletion and visibility settings. |

By default, all users can create top-level groups and change their usernames.
Users with [administrator access](../administration/user_settings.md) can change this behavior.

## Group permissions

Any user can remove themselves from a group, unless they are the only Owner of
the group.

The following table lists the group permissions available for each role.

> [!note]
> The Minimal Access role is not included because it has no permissions.

### Groups

Group permissions for [group features](group/_index.md):

| Action                                                                                      | Guest | Planner | Reporter | Security Manager | Developer | Maintainer | Owner |
| ------------------------------------------------------------------------------------------- | :---: | :-----: | :------: | :--------------: | :-------: | :--------: | :---: |
| Browse group                                                                                |   ✓   |    ✓    |    ✓     |        ✓         |     ✓     |     ✓      |   ✓   |
| [Search](search/_index.md) projects in group                                                |   ✓   |    ✓    |    ✓     |        ✓         |     ✓     |     ✓      |   ✓   |
| [Search](search/_index.md) subgroups in group                                               |   ✓   |    ✓    |    ✓     |        ✓         |     ✓     |     ✓      |   ✓   |
| View group [audit events](compliance/audit_events.md)[^developers-maintainers-view]                          |       |         |          |        ✓         |     ✓     |     ✓      |   ✓   |
| Create project in group[^developers-maintainers-owners]                                                        |       |         |          |                  |     ✓     |     ✓      |   ✓   |
| Create subgroup[^maintainers-users-maintainer]                                                                |       |         |          |                  |           |     ✓      |   ✓   |
| Change custom settings for [project integrations](project/integrations/_index.md)           |       |         |          |                  |           |            |   ✓   |
| Edit [epic](group/epics/_index.md) comments (posted by any user)                            |       |         |          |                  |           |     ✓      |   ✓   |
| Fork project into a group                                                                   |       |         |          |                  |           |     ✓      |   ✓   |
| View [Billing](../subscriptions/manage_subscription.md#view-subscription)[^does-apply-subgroups]      |       |         |          |                  |           |            |   ✓   |
| View group [Usage quotas](storage_usage_quotas.md) page[^does-apply-subgroups]                        |       |         |          |                  |           |            |   ✓   |
| [Migrate group](group/import/_index.md)                                                     |       |         |          |                  |           |            |   ✓   |
| Archive group                                                                               |       |         |          |                  |           |            |   ✓   |
| Delete group                                                                                |       |         |          |                  |           |            |   ✓   |
| Transfer group                                                                              |       |         |          |                  |           |            |   ✓   |
| Manage [subscriptions, storage, and compute minutes](../subscriptions/manage_seats.md#gitlabcom-billing-and-usage) |       |         |          |                  |           |            |   ✓   |
| Manage [group access tokens](group/settings/group_access_tokens.md)                         |       |         |          |                  |           |            |   ✓   |
| Change group visibility level                                                               |       |         |          |                  |           |            |   ✓   |
| Edit group settings                                                                         |       |         |          |                  |           |            |   ✓   |
| Configure project templates                                                                 |       |         |          |                  |           |            |   ✓   |
| Configure [SAML SSO](group/saml_sso/_index.md)[^does-apply-subgroups]                                 |       |         |          |                  |           |            |   ✓   |
| Disable notification emails                                                                 |       |         |          |                  |           |            |   ✓   |
| Import [project](project/settings/import_export.md)                                         |       |         |          |                  |           |     ✓      |   ✓   |

[^developers-maintainers-view]: Developers and Maintainers can view events based on their individual actions only. For more
    information, see the [prerequisites](compliance/audit_events.md#prerequisites).
[^developers-maintainers-owners]: Developers, Maintainers, and Owners: Only if the project creation role is set
    [for the instance](../administration/settings/visibility_and_access_controls.md#define-which-roles-can-create-projects)
    or [for the group](group/_index.md#specify-who-can-add-projects-to-a-group).
    <br>Developers: Developers can push commits to the default branch of a new project only
    if the [default branch protection](group/manage.md#change-the-default-branch-protection-of-a-group)
    is set to **Not protected**, or set to
    **Protected** with developers allowed to push or to push the initial commit.
[^maintainers-users-maintainer]: Maintainers: Only if users with the Maintainer role [can create subgroups](group/subgroups/_index.md#change-who-can-create-subgroups).
[^does-apply-subgroups]: Does not apply to subgroups.

### Group analytics

Group permission for [analytics](analytics/_index.md) features including value streams, product analytics, and insights:

| Action                                                             | Guest | Planner | Reporter | Security Manager | Developer | Maintainer | Owner |
| ------------------------------------------------------------------ | :---: | :-----: | :------: | :--------------: | :-------: | :--------: | :---: |
| View [GitLab Duo and SDLC trends](analytics/duo_and_sdlc_trends.md)                        |       |         |    ✓     |        ✓         |     ✓     |     ✓      |   ✓   |
| View [insights](project/insights/_index.md)                        |   ✓   |    ✓    |    ✓     |        ✓         |     ✓     |     ✓      |   ✓   |
| View [insights](project/insights/_index.md) charts                 |   ✓   |    ✓    |    ✓     |        ✓         |     ✓     |     ✓      |   ✓   |
| View [issue analytics](group/issues_analytics/_index.md)           |   ✓   |    ✓    |    ✓     |        ✓         |     ✓     |     ✓      |   ✓   |
| View contribution analytics                                        |   ✓   |    ✓    |    ✓     |        ✓         |     ✓     |     ✓      |   ✓   |
| View value stream analytics                                        |       |         |    ✓     |        ✓         |     ✓     |     ✓      |   ✓   |
| View [productivity analytics](analytics/productivity_analytics.md) |       |         |    ✓     |        ✓         |     ✓     |     ✓      |   ✓   |
| View [group DevOps adoption](group/devops_adoption/_index.md)      |       |         |    ✓     |        ✓         |     ✓     |     ✓      |   ✓   |
| View metrics dashboard annotations                                 |       |         |    ✓     |        ✓         |     ✓     |     ✓      |   ✓   |
| Manage metrics dashboard annotations                               |       |         |          |                  |     ✓     |     ✓      |   ✓   |

### Group application security

Group permissions for [Application Security](application_security/secure_your_application.md) features including dependency management, security analyzers, security policies, and vulnerability management.

| Action                                                                           | Guest | Planner | Reporter | Security Manager | Developer | Maintainer | Owner |
| -------------------------------------------------------------------------------- | :---: | :-----: | :------: | :--------------: | :-------: | :--------: | :---: |
| View [dependency list](application_security/dependency_list/_index.md)           |       |         |          |        ✓         |     ✓     |     ✓      |   ✓   |
| View [vulnerability report](application_security/vulnerability_report/_index.md) |       |         |          |        ✓         |     ✓     |     ✓      |   ✓   |
| View [security dashboard](application_security/security_dashboard/_index.md)     |       |         |          |        ✓         |     ✓     |     ✓      |   ✓   |
| Create [security policy project](application_security/policies/_index.md)        |       |         |          |                  |           |            |   ✓   |
| Assign [security policy project](application_security/policies/_index.md)        |       |         |          |                  |           |            |   ✓   |

### Group CI/CD

Group permissions for [CI/CD](../ci/_index.md) features including runners, variables, and protected environments:

| Action                                | Guest | Planner | Reporter | Security Manager | Developer | Maintainer | Owner |
| ------------------------------------- | :---: | :-----: | :------: | :--------------: | :-------: | :--------: | :---: |
| View instance runner                  |   ✓   |    ✓    |     ✓    |        ✓         |     ✓     |     ✓      |   ✓   |
| View group runners                    |       |         |          |                  |           |     ✓      |   ✓   |
| Manage group-level Kubernetes cluster |       |         |          |                  |           |     ✓      |   ✓   |
| Manage group runners                  |       |         |          |                  |           |            |   ✓   |
| Manage group level CI/CD variables    |       |         |          |                  |           |            |   ✓   |
| Manage group protected environments   |       |         |          |                  |           |            |   ✓   |

### Group compliance

Group permissions for [compliance](compliance/_index.md) features including compliance center, audit events, compliance frameworks, and licenses.

| Action                                                                                 | Guest | Planner | Reporter | Security Manager | Developer | Maintainer | Owner |
| -------------------------------------------------------------------------------------- | :---: | :-----: | :------: | :--------------: | :-------: | :--------: | :---: |
| View [audit events](compliance/audit_events.md)[^users-view-events]                           |       |         |          |        ✓         |     ✓     |     ✓      |   ✓   |
| View licenses in [dependency list](application_security/dependency_list/_index.md)     |       |         |          |        ✓         |     ✓     |     ✓      |   ✓   |
| View [compliance center](compliance/compliance_center/_index.md)                       |       |         |          |        ✓         |           |            |   ✓   |
| Manage [compliance frameworks](compliance/compliance_frameworks/_index.md)             |       |         |          |        ✓         |           |            |   ✓   |
| Assign [compliance frameworks](compliance/compliance_frameworks/_index.md) to projects[^compliance-framework-removal] |       |         |          |        ✓         |           |            |   ✓   |
| Manage [audit streams](compliance/audit_event_streaming.md)                            |       |         |          |        ✓         |           |            |   ✓   |

[^compliance-framework-removal]: Removing a compliance framework with a configured
    [compliance pipeline](compliance/compliance_pipelines.md) from a project requires the Owner role
    for the project's top-level group or for the group that owns the framework.

[^users-view-events]: Users can view events based on their individual actions only. For more details, see the [prerequisites](compliance/audit_events.md#prerequisites).

### Group GitLab Duo

Group permissions for [GitLab Duo](gitlab_duo/_index.md):
