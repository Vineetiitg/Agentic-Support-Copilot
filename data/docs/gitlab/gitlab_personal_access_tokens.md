<!-- Source: https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/user/profile/personal_access_tokens.md -->
- Tier: Free, Premium, Ultimate
- Offering: GitLab.com, GitLab Self-Managed, GitLab Dedicated

Personal access tokens provide authenticated access to GitLab. They are an alternative to [OAuth2 tokens](../../api/oauth2.md)
and are similar to group access tokens and project access tokens, but are attached to a user rather than a group or project.

You can use a personal access token to authenticate:

- With the [GitLab API](../../api/rest/authentication.md#personal-project-and-group-access-tokens).
- With Git over HTTPS. Use:
  - Any non-blank value as a username.
  - The personal access token as the password.

> [!note]
> You must authenticate with a personal access token if
> [two-factor authentication (2FA)](account/two_factor_authentication.md) or
> [SAML](../../integration/saml.md#password-generation-for-users-created-through-saml) is enabled.

Some GitLab features that require a username, like the
[GitLab-managed Terraform state backend](../infrastructure/iac/terraform_state.md#use-your-gitlab-backend-as-a-remote-data-source)
and the [container registry](../packages/container_registry/authenticate_with_container_registry.md),
use a personal access token with a GitLab username. In these cases, the username is required
but is not evaluated as part of authentication. For more information, see [issue 212953](https://gitlab.com/gitlab-org/gitlab/-/issues/212953).

On GitLab Self-Managed and GitLab Dedicated instances, administrators can use the
[user tokens API](../../api/user_tokens.md#create-an-impersonation-token) to create impersonation
tokens to authenticate as a specific user.

## Create a personal access token

> [!flag]
> The availability of the extended maximum allowable lifetime limit is controlled by a feature flag.
> For more information, see the history.

To create a personal access token:

1. In the upper-right corner, select your avatar.
1. Select **Edit profile**.
1. In the left sidebar, select **Access** > **Personal access tokens**.
1. From the **Generate token** dropdown list, select **Legacy token**.
1. In **Token name**, enter a name for the token.
1. Optional. In **Token description**, enter a description for the token.
1. In **Expiration date**, enter an expiry date for the token.
   - The token expires at midnight UTC on that date.
   - If you do not enter a date, the expiry date is set to 365 days from today.
   - By default, the expiry date cannot be more than 365 days from today. On GitLab 17.6 and later,
     administrators can [modify the maximum lifetime of access tokens](../../administration/settings/account_and_limit_settings.md#limit-the-lifetime-of-access-tokens).
1. Select one or more [personal access token scopes](../../security/tokens/access_token_scopes.md).
1. Select **Generate token**.

A personal access token is displayed. Save the personal access token somewhere safe. After you leave
or refresh the page, you cannot view it again.

All access tokens inherit the
[default prefix setting](../../administration/settings/account_and_limit_settings.md#personal-access-token-prefix)
configured for personal access tokens.

### Prefill personal access token details

You can prefill a personal access token's details by appending the `name`, `description`, and
`scopes` parameters to the URL. For example:

```plaintext
https://gitlab.example.com/-/user_settings/personal_access_tokens?name=Example+Access+token&description=My+description&scopes=api,read_user
```

The URL must include at least one valid scope. The `name` and `description` parameters are optional in the URL, but
you must enter a token name on the creation form if the URL doesn't include one.

> [!note]
> Personal access tokens must be treated carefully. For guidance on managing personal access tokens,
see [token security considerations](../../security/tokens/_index.md#security-considerations).

## Authenticate with an access token

Use an access token to authenticate with the GitLab REST API, Git over HTTPS, and
third-party tools that integrate with GitLab.

### Use REST API

Pass your token in the `PRIVATE-TOKEN` header:

```shell
curl --header "PRIVATE-TOKEN: <your_access_token>" \
  --url "https://gitlab.example.com/api/v4/projects"
```

For full details, see
[REST API authentication](../../api/rest/authentication.md#personal-project-and-group-access-tokens).

### Use Git over HTTPS

Use a personal access token to authenticate Git operations over HTTPS, including `clone`, `fetch`,
`pull`, and `push`.

To clone, fetch, and pull, use a token with the `read_repository` scope.
To push, use a token with the `write_repository` scope.
The `api` scope also grants these permissions.

When Git prompts for credentials, enter:

- Username: Any string that is not empty. GitLab does not validate this value.
- Password: Your personal access token.

For example, to clone a repository:

```shell
git clone https://gitlab.example.com/<namespace>/<project>.git
```

You can also include the token in the repository URL.
This method stores your token in your shell history and in the repository's `.git/config` file:

```shell
git clone https://<username>:<your_access_token>@gitlab.example.com/<namespace>/<project>.git
```

If you omit the token from the URL, Git prompts you for credentials.
To authenticate without a personal access token, use an
[OAuth credential helper](account/two_factor_authentication.md#oauth-credential-helpers).

To push a local repository to an empty project, add the project as a remote, then push:

```shell
git remote add origin https://gitlab.example.com/<namespace>/<project>.git
git push --set-upstream origin <branch_name>
```

### Use third-party tools and IDE extensions

Tools that integrate with GitLab, such as IDE extensions, CI/CD tools, and automation
scripts, accept a personal access token for authentication. Each tool's documentation describes
the scopes it requires and how to enter your token:

- [GitLab CLI (`glab`)](https://docs.gitlab.com/cli/#authenticate-with-gitlab)
- [GitLab for VS Code extension](../../editor_extensions/visual_studio_code/setup.md#authenticate-with-gitlab)
- [GitLab Duo plugin for JetBrains IDEs](../../editor_extensions/jetbrains_ide/setup.md#authenticate-with-gitlab)
- [GitLab for Visual Studio extension](../../editor_extensions/visual_studio/setup.md#authenticate-with-gitlab)
- [GitLab for Eclipse](../../editor_extensions/eclipse/setup.md#authenticate-with-gitlab)
- [GitLab plugin for Neovim](../../editor_extensions/neovim/setup.md#authenticate-with-gitlab)

For CI/CD pipelines, [CI/CD job tokens](../../ci/jobs/ci_job_token.md) are recommended instead.

For personal access token security guidance, see
[token security considerations](../../security/tokens/_index.md#security-considerations).

## View token usage information

The personal access tokens page displays information about your access tokens.

From this page, you can perform the following actions:

- Create, rotate, and revoke personal access tokens.
- View all active and inactive personal access tokens.
- View token information including scopes, assigned roles, and expiration dates.
- View usage information including usage dates and the last five distinct connection IP addresses.
  > [!note]
  > GitLab periodically updates token usage information when the token performs a Git operation or
  > authenticates an operation with the [REST](../../api/rest/_index.md) or
  > [GraphQL](../../api/graphql/_index.md) API. Token usage times are updated every 10 minutes.
  > Token usage IP addresses update every minute.

To view your personal access tokens:

1. In the upper-right corner, select your avatar.
1. Select **Edit profile**.
1. In the left sidebar, select **Access** > **Personal access tokens**.

Select the name of a token to open the details panel. By default, only active tokens are displayed.
Use the search bar to filter the list of access tokens.

## Rotate a personal access token

Rotate a token to create a new token with the same permissions and scope as the original.
The original token becomes inactive immediately, and GitLab retains both versions for
audit purposes.

> [!warning]
> This action cannot be undone. Tools that rely on a rotated access token will stop working until
> you reference your new token.

To rotate a personal access token:

1. In the upper-right corner, select your avatar.
1. Select **Edit profile**.
1. In the left sidebar, select **Access** > **Personal access tokens**.
1. Next to an active token, select the vertical ellipsis ().
1. Select **Rotate** ().
1. On the confirmation dialog, select **Rotate**.

## Revoke a personal access token

Revoke a token to immediately invalidate it and prevent further use. GitLab retains the token for
audit purposes. You cannot permanently delete tokens, but you can filter token lists to show only
active tokens.

> [!warning]
> This action cannot be undone. Tools that rely on a revoked access token will stop working until
> you add a new token.

To revoke a personal access token:

1. In the upper-right corner, select your avatar.
1. Select **Edit profile**.
1. In the left sidebar, select **Access** > **Personal access tokens**.
1. Next to an active token, select the vertical ellipsis ().
1. Select **Revoke** ().
1. On the confirmation dialog, select **Revoke**.

## Access token expiration

Personal, group, project, and impersonation access tokens expire at midnight UTC on the expiry date.
Expired tokens can no longer be used to authenticate requests and cannot be reactivated.
You must create a new token instead.

By default, new access tokens must have an expiry date.
If an expiry date isn't explicitly set during token creation, an expiry date of 365 days from the current date is applied.
If an administrator [turns off this requirement](../../administration/settings/account_and_limit_settings.md#require-expiration-dates-for-new-access-tokens),
new tokens created without an expiry date never expire.

In GitLab Ultimate, administrators can configure a
[maximum allowable lifetime](../../administration/settings/account_and_limit_settings.md#limit-the-lifetime-of-access-tokens)
for access tokens.

Depending on your GitLab version and offering, your existing access tokens might have an expiry date
automatically applied when upgrading GitLab versions. For more information,
see [non-expiring access tokens](../../update/deprecations.md#non-expiring-access-tokens).

### Personal access token expiry emails

GitLab runs a daily check at 1:00 AM UTC to identify personal access tokens that expire soon.
Users are notified by email seven days before a token expires. In
GitLab 17.6 and later, notifications are also sent 30 and 60 days before a token expires.

### Personal access token expiry calendar

You can subscribe to an iCalendar endpoint which contains events at the expiry date for each token. After signing in, this endpoint is available at `/-/user_settings/personal_access_tokens.ics`.

### Create a service account personal access token with no expiry date

You can [create a personal access token for a service account](../../api/service_accounts.md#create-a-personal-access-token-for-a-group-service-account) with no expiry date. These personal access tokens never expire.

> [!note]
> Allowing personal access tokens for service accounts to be created with no expiry date only affects tokens created after you change this setting. It does not affect existing tokens.

#### GitLab.com

Prerequisites:

- You must have the Owner role for the top-level group.

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **General**.
1. Expand **Permissions and group features**.
1. Under **Personal access tokens**, clear the **Require expiration dates for service accounts** checkbox.

You can now create personal access tokens for a service account user with no expiry date.

#### GitLab Self-Managed

Prerequisites:

- You must be an administrator for your GitLab Self-Managed instance.

1. In the upper-right corner, select **Admin**.
1. In the left sidebar, select **Settings** > **General**.
1. Expand **Account and limit**.
1. Clear the **Require expiration date for service accounts** checkbox.

You can now create personal access tokens for a service account user with no expiry date.

On GitLab Self-Managed Community Edition (CE), the **Require expiration date for service accounts** checkbox is not available. Use the [**Require expiration date**](../../administration/settings/account_and_limit_settings.md#require-expiration-dates-for-new-access-tokens) setting instead.

## Disable access tokens

- Tier: Premium, Ultimate
- Offering: GitLab Self-Managed, GitLab Dedicated

Prerequisites:

- Administrator access.

You can prevent users from authenticating with access tokens across your entire GitLab
instance. This setting affects personal access tokens, group access tokens, project
access tokens, and impersonation tokens. This setting also applies to personal access
tokens for service accounts.

When you disable access tokens, the following rules apply:

- Users cannot sign in to GitLab with personal access tokens.
- The personal access tokens page returns a `404 Not Found` error.
- Feed tokens for RSS, Atom, and calendar feeds stop working.
- API requests authenticated with personal access tokens are rejected.

To disable access tokens for the instance:

1. In the upper-right corner, select **Admin**.
1. In the left sidebar, select **Settings** > **General**.
1. Expand **Account and limit**.
1. Select the **Disable access tokens** checkbox.
1. Select **Save changes**.

You can also use the [`disable_personal_access_tokens` attribute](../../api/settings.md#available-settings) in the application settings API.

## Disable personal access tokens for enterprise users

- Tier: Premium, Ultimate
- Offering: GitLab.com

Prerequisites:

- The Owner role for the group that the enterprise user belongs to.

Disabling the personal access tokens of a group's [enterprise users](../enterprise_user/_index.md):

- Stops the enterprise users from creating new personal access tokens. This behavior applies
  even if an enterprise user is also an administrator of the group.
- Disables the existing personal access tokens of the enterprise users.

> [!warning]
> Disabling personal access tokens for enterprise users does not disable personal access tokens for [service accounts](service_accounts.md).

To disable the enterprise users' personal access tokens:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **General**.
1. Expand **Permissions and group features**.
1. Under **Enterprise users**, select **Disable personal access tokens**.
1. Select **Save changes**.

When you delete or block an enterprise user account, their personal access tokens are automatically revoked.
