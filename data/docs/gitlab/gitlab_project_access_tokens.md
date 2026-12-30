<!-- Source: https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/user/project/settings/project_access_tokens.md -->
- Offering: GitLab.com, GitLab Self-Managed, GitLab Dedicated

Project access tokens provide authenticated access to a specific project. They are similar to
group access tokens and personal access tokens, but are scoped to the associated project rather
than a group or user. You cannot use project access tokens to access resources in other projects,
or to create other group, project, or personal access tokens.

You can use a project access token to authenticate:

- With the [GitLab API](../../../api/rest/authentication.md#personal-project-and-group-access-tokens).
- With Git over HTTPS. Use:
  - Any non-blank value as a username.
  - The project access token as the password.

  For examples of cloning and pushing, see
  [use Git over HTTPS](../../profile/personal_access_tokens.md#use-git-over-https).
  Those examples use a personal access token. Use your project access token in its place.

Prerequisites:

- The Maintainer or Owner role for the project.

> [!note]
> On GitLab.com, project access tokens require a Premium or Ultimate subscription. During a
> [trial](https://about.gitlab.com/free-trial/#what-is-included-in-my-free-trial-what-is-excluded),
> you are limited to one project access token.
>
> On GitLab Self-Managed and GitLab Dedicated, project access tokens are available with any license.

## Create a project access token

> [!flag]
> The availability of the extended maximum allowable lifetime limit is controlled by a feature flag.
> For more information, see the history.

To create a project access token:

1. In the top bar, select **Search or go to** and find your project.
1. In the left sidebar, select **Settings** > **Access tokens**.
1. Select **Add new token**.
1. In **Token name**, enter a name. The token name is visible to any user with permissions to view the project.
1. Optional. In **Token description**, enter a description for the token.
1. In **Expiration date**, enter an expiry date for the token.
   - The token expires at midnight UTC on that date.
   - If you do not enter a date, the expiry date is set to 365 days from today.
   - By default, the expiry date cannot be more than 365 days from today. On GitLab 17.6 and later,
     administrators can [modify the maximum lifetime of access tokens](../../../administration/settings/account_and_limit_settings.md#limit-the-lifetime-of-access-tokens).
1. Select a role for the token.
1. Select one or more [project access token scopes](../../../security/tokens/access_token_scopes.md).
1. Select **Create project access token**.

A project access token is displayed. Save the project access token somewhere safe. After you leave
or refresh the page, you cannot view it again.

All project access tokens inherit the
[default prefix setting](../../../administration/settings/account_and_limit_settings.md#personal-access-token-prefix)
configured for personal access tokens.

> [!warning]
> Project access tokens are treated as internal users.
> If an internal user creates a project access token, that token can access
> all projects that have visibility level set to Internal.

## View your access tokens

The project access tokens page displays information about your access tokens.

From this page, you can perform the following actions:

- Create, rotate, and revoke project access tokens.
- View all active and inactive project access tokens.
- View token information including scopes, assigned roles, and expiration dates.
- View usage information including usage dates and the last five distinct connection IP addresses.
  > [!note]
  > GitLab periodically updates token usage information when the token performs a Git operation or
  > authenticates an operation with the [REST](../../../api/rest/_index.md) or
  > [GraphQL](../../../api/graphql/_index.md) API. Token usage times are updated every 10 minutes.
  > Token usage IP addresses update every minute.

To view your project access tokens:

1. In the top bar, select **Search or go to** and find your project.
1. In the left sidebar, select **Settings** > **Access tokens**.

Active and usable access tokens are stored in the **Active project access tokens** section.
Expired, rotated, or revoked tokens are stored in the **Inactive project access tokens** section.

The token list does not show who created a token.
On GitLab Premium and Ultimate, users with the Maintainer or Owner role for the project
can find who created a token in the [project audit events](../../compliance/audit_events.md#project-audit-events).
Look for the `project_access_token_created` event.

## Rotate a project access token

Rotate a token to create a new token with the same permissions and scope as the original.
The new token uses the same bot user as the original token.
The original token becomes inactive immediately, and GitLab retains both versions for
audit purposes. You can view both active and inactive tokens on the access tokens page.

On GitLab Self-Managed and GitLab Dedicated, you can modify the
[retention period for inactive tokens](../../../administration/settings/account_and_limit_settings.md#inactive-project-and-group-access-token-retention-period).

> [!warning]
> This action cannot be undone. Tools that rely on a rotated access token will stop working until
> you reference your new token.

To rotate a project access token:

1. In the top bar, select **Search or go to** and find your project.
1. In the left sidebar, select **Settings** > **Access tokens**.
1. For the relevant token, select **Rotate** ().
1. In the confirmation dialog, select **Rotate**.

## Revoke a project access token

Revoke a token to immediately invalidate it and prevent further use. Revoked tokens are not
deleted immediately, but you can filter token lists to show only active tokens.
By default, GitLab deletes a bot user and all of its tokens 30 days after the last of
those tokens is revoked or expires.
Rotated tokens use the same bot user, so tokens from earlier rotations stay on the access
tokens page while the latest token is active. For more information, see
[inactive token retention](../../../administration/settings/account_and_limit_settings.md#inactive-project-and-group-access-token-retention-period).

> [!warning]
> This action cannot be undone. Tools that rely on a revoked access token will stop working until
> you add a new token.

To revoke a project access token:

1. In the top bar, select **Search or go to** and find your project.
1. In the left sidebar, select **Settings** > **Access tokens**.
1. For the relevant token, select **Revoke** ().
1. In the confirmation dialog, select **Revoke**.

## Access token expiration

Personal, group, and project access tokens expire at midnight UTC on the expiry date.
After they expire, they can no longer be used to authenticate requests.

New access tokens must have an expiry date. If an expiry date isn't
explicitly set during token creation, an expiry date of 365 days from the current date is applied.
In GitLab Ultimate, administrators can configure a
[maximum allowable lifetime](../../../administration/settings/account_and_limit_settings.md#limit-the-lifetime-of-access-tokens)
for access tokens.

Depending on your GitLab version and offering, your existing access tokens might have an expiry date
automatically applied when upgrading GitLab versions. For more information,
see [non-expiring access tokens](../../../update/deprecations.md#non-expiring-access-tokens).

### Project access token expiry emails

GitLab runs a daily check at 1:00 AM UTC to identify project access tokens that expire soon.
Direct members with the Maintainer or Owner role are notified by email seven days before a token
expires. In GitLab 17.6 and later, notifications are also sent 30 and 60 days before a token expires.

In GitLab 17.7 and later, members with an inherited Maintainer or Owner role can also receive
these emails. You can configure this for every group and project on the
[GitLab instance](../../../administration/settings/email.md#group-and-project-access-token-expiry-emails-to-inherited-members)
or a [specific parent group](../../group/manage.md#expiry-emails-for-group-and-project-access-tokens).
If applied to a parent group, this setting is inherited by all descendant groups and projects.

By default, expired tokens appear in the inactive project access tokens section until GitLab
deletes the bot user, 30 days after its last token becomes inactive.
On GitLab Self-Managed, you can modify this
[retention period](../../../administration/settings/account_and_limit_settings.md#inactive-project-and-group-access-token-retention-period).

## Bot users for projects

When you create a project access token, GitLab creates a bot user and associates it with the token.

Bot users have the following properties:

- They are granted permissions that correspond with the role and scope of the associated access token.
- They are members of the project, but cannot be removed from the project or added directly
  to any other groups or projects.
- They are [non-billable users](../../../subscriptions/manage_seats.md#criteria-for-non-billable-users)
  and do not count towards your license limit.
- Their contributions are associated with the bot user account.
- When removed, their contributions are moved to a
  [ghost user](../../profile/account/delete_account.md#associated-records).

When the bot user is created, the following attributes are defined:

| Attribute | Value                                                                                                    | Example |
| --------- | -------------------------------------------------------------------------------------------------------- | ------- |
| Name      | The name of the associated access token.                                                                 | `Main token - Read registry` |
| Username  | Generated in this format: `project_{project_id}_bot_{random_string}`                                     | `project_123_bot_4ffca233d8298ea1` |
| Email     | Generated in this format: `project_{project_id}_bot_{random_string}@noreply.{Gitlab.config.gitlab.host}` | `project_123_bot_4ffca233d8298ea1@noreply.example.com` |

## Restrict the creation of project access tokens

To limit potential abuse, you can restrict users from creating access tokens for projects in a
top-level group. Any existing tokens remain valid until they expire or are manually revoked.

For more information, see [restrict the creation of group and project access tokens](../../group/settings/group_access_tokens.md#restrict-the-creation-of-group-and-project-access-tokens).

## Related topics

- [Personal access tokens](../../profile/personal_access_tokens.md)
- [Group access tokens](../../group/settings/group_access_tokens.md)
- [Project access tokens API](../../../api/project_access_tokens.md)
