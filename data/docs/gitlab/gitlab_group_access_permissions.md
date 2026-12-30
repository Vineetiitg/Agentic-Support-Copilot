<!-- Source: https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/user/group/access_and_permissions.md -->
- Tier: Free, Premium, Ultimate
- Offering: GitLab.com, GitLab Self-Managed, GitLab Dedicated

Configure your groups to control group permissions and access.
For more information, see also [Sharing projects and groups](../project/members/sharing_projects_groups.md).

## Restrict Git access protocols

You can set the permitted protocols used to access a group's repositories to either SSH, HTTPS, or both. This setting
is disabled when the [instance setting](../../administration/settings/visibility_and_access_controls.md#configure-enabled-git-access-protocols) is
configured by an administrator.

To change the permitted Git access protocols for a group:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **General**.
1. Expand the **Permissions and group features** section.
1. Choose the permitted protocols from **Enabled Git access protocols**.
1. Select **Save changes**.

## Restrict group access by IP address

- Tier: Premium, Ultimate
- Offering: GitLab.com, GitLab Self-Managed, GitLab Dedicated

To ensure only people from your organization can access particular resources, you can restrict access to groups by IP
address. This top-level group setting applies to:

- The GitLab UI, including subgroups, projects, and issues. It does not apply to GitLab Pages.
- The API.
- On GitLab Self-Managed you can also configure
  [globally-allowed IP address ranges](../../administration/settings/visibility_and_access_controls.md#configure-globally-allowed-ip-address-ranges)
  for the group.

Administrators can combine restricted access by IP address with
[globally-allowed IP addresses](../../administration/settings/visibility_and_access_controls.md#configure-globally-allowed-ip-address-ranges).

> [!warning]
> IP restriction requires proper configuration of the `X-Forwarded-For` header. To limit the risk
> of IP spoofing, you must overwrite, and not append, any `X-Forwarded-For` headers sent by clients.
>
> For deployments without an upstream proxy or load balancer, configure the server that receives direct
> requests from users to preserve the original client IP address and overwrite any `X-Forwarded-For` headers.
> In NGINX, for example, modify your configuration file to include:
>
> ```plaintext
> proxy_set_header X-Forwarded-For $remote_addr;
> ```
>
> For deployments with an upstream proxy or load balancer, configure the proxy or load balancer to
> preserve the original client IP address and overwrite any `X-Forwarded-For` headers. This approach ensures that
> GitLab receives the full chain of IPs, starting from the original client, and can correctly evaluate
> the IP restrictions. In NGINX, for example, modify your configuration file to include:
>
> ```plaintext
> proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
> ```

To restrict group access by IP address:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **General**.
1. Expand the **Permissions and group features** section.
1. In the **Restrict access by IP address** text box, enter a list of IPv4 or IPv6
   address ranges in CIDR notation:

   ```txt
   192.168.1.0/24
   10.0.0.0/8
   2001:db8::/32
   203.0.113.5/32
   ```

   You must manually add each IP address entry. Adding multiple entries separated by a comma or space is not supported. Support for bulk entries is proposed in [issue 468998](https://gitlab.com/gitlab-org/gitlab/-/work_items/468998).

   This list:
   - Has no limit on the number of IP address ranges.
   - Applies to both SSH or HTTP authorized IP address ranges. You cannot split
     this list by type of authorization.
1. Select **Save changes**.

### Security implications

IP access restrictions limit access to groups and projects, but are not a complete firewall.
While this feature generally limits access to group and project resources, some information
may still be accessible to restricted users. Keep in mind the following (non-exhaustive)
list of security implications when accessing GitLab from a disallowed IP address:

- Administrators and group Owners can always access group settings.
- Administrators can always access projects in the group. This includes cloning code.
- Group Owners can always access subgroups, but not any projects in the group or subgroups.
- Users can always access shared resources.
- Users can always view the names and hierarchies of groups and projects.
- Users can always use the [reply by email feature](../../administration/reply_by_email.md)
  to create and edit comments on issues or merge requests.
- Users can create issues and merge requests by email with their
  [incoming email token](../../security/tokens/_index.md#incoming-email-token), because
  incoming email is not subject to IP restrictions.
- Users can sometimes view push, merge, issue, or comment events on their dashboard.
- IP restrictions always apply to public projects, but cached project files may sometimes be accessible.
- IP restrictions always apply to Git operations through SSH on GitLab.com and GitLab Dedicated.
  GitLab Self-Managed instances should use `gitlab-sshd` with
  [PROXY protocol](../../administration/operations/gitlab_sshd.md#proxy-protocol-support) enabled.
- IP restrictions apply to Git clone operations performed by CI/CD jobs, except on GitLab.com hosted runners
  on Linux and Windows.
  Git LFS object downloads and container registry requests are always subject to IP restrictions,
  including on GitLab.com hosted runners.
- IP restrictions do not apply to runner registration. If a runner outside the allowed ranges
  picks up a job, the job fails with the error
  `This job could not be executed because group IP address restrictions are enabled, and the runner's IP address is not in the allowed range.`
- IP restrictions might not apply to forked projects or actions that indirectly interact with issues
  or artifacts in an IP-restricted group. For example, a merge request that closes an issue in an
  IP-restricted group by using an issue reference in the merge request description.
- IP restrictions apply to project and group access tokens, service accounts, deploy keys, and deploy tokens.
- IP restrictions do not apply to [Artifact Central](https://docs.gitlab.com/artifact-central/authenticate/#ip-address-restrictions).
  A client with a valid token can authenticate from any IP address.

### GitLab.com access restrictions

On GitLab.com, group IP address restrictions do not block [hosted runners for GitLab.com](../../ci/runners/hosted_runners/_index.md).
The hosted runner infrastructure is included in the GitLab.com
[globally-allowed IP address ranges](../../administration/settings/visibility_and_access_controls.md#configure-globally-allowed-ip-address-ranges),
so hosted runners can run jobs for projects in your group without being added to your group's allowlist.

[Hosted runners on macOS](../../ci/runners/hosted_runners/macos.md) are an exception.
They run on AWS in the `us-east-1` region, outside the globally-allowed IP address ranges,
so group IP address restrictions apply to them.
In a group with IP address restrictions, a hosted runner on macOS picks up the job,
but the job fails at the Git clone with
`remote: Insufficient permissions to pull from the repository of project #<id>.`
GitLab does not provide static IP addresses for hosted runners on macOS.
Instead, use a group or project runner on macOS with a fixed IP address,
and add that address to your group's allowlist.
Support for group IP address restrictions is proposed as a prerequisite for general availability.
For more information, see [issue 525874](https://gitlab.com/gitlab-org/gitlab/-/work_items/525874).

> [!note]
> Git LFS object downloads and container registry requests are exceptions.
> When group IP address restrictions are enabled, a job on a hosted runner on Linux or Windows
> can clone the repository, but these operations fail:
>
> - Git LFS object downloads.
>   The fix is proposed in [issue 634546](https://gitlab.com/gitlab-org/gitlab/-/issues/634546).
> - Image pulls from and pushes to the GitLab container registry.
>   The fix is proposed in [issue 635361](https://gitlab.com/gitlab-org/gitlab/-/issues/635361).

As a workaround, to use the container registry from hosted runners in a group with IP address
restrictions, add the hosted runner IP addresses to your group's allowlist.
Hosted runners can run in more than one Google Cloud region, so an allowlist that covers only
one region can cause intermittent job failures.
To find the hosted runner regions, see [IP range](../gitlab_com/_index.md#ip-range).
Alternatively, use group or project runners with a fixed IP address, and add only that address
to your allowlist.

To prevent hosted runners from running jobs for projects in your group,
[disable instance runners for the group](../../ci/runners/runners_scope.md#disable-instance-runners-for-a-group)
and do not allow projects and subgroups to override the setting.
Jobs then run only on group or project runners that you register.

## Restrict group access by domain

- Tier: Premium, Ultimate
- Offering: GitLab.com, GitLab Self-Managed, GitLab Dedicated

You can define an email domain allowlist at the top-level namespace to restrict which users can
access a group and its projects. A user's primary email domain must match an entry in the allowlist
to access that group. Subgroups inherit the same allowlist.

To restrict group access by domain:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **General**.
1. Expand the **Permissions and group features** section.
1. In the **Restrict membership by email domain** text box, enter a domain name,
   for example `example.com`, and press <kbd>Enter</kbd>.
   To allow more domains, enter each one and press <kbd>Enter</kbd>.

   Enter the domain name only.
   Use lowercase letters.
   Do not include `@`, wildcards (`*`), or spaces.

   An entry does not match its subdomains.
   To allow `user@dev.example.com`, add `dev.example.com` as a separate entry.
1. Select **Save changes**.

The next time you attempt to add a user to the group, their [primary email](../profile/_index.md#change-your-primary-email)
must match one of the allowed domains.

You cannot restrict using the most popular public email domains, such as:

- `aol.com`, `gmail.com`, `hotmail.co.uk`, `hotmail.com`,
- `hotmail.fr`, `icloud.com`, `live.com`, `mail.com`,
- `me.com`, `msn.com`, `outlook.com`,
- `proton.me`, `protonmail.com`, `tutanota.com`,
- `yahoo.com`, `yandex.com`, `zohomail.com`

When you share a group, both the source and target namespaces must allow the domains of the members' email addresses.

> [!note]
> Removing a domain from the **Restrict membership by email domain** list does not remove existing users with that domain from the group or its projects.
> Also, if you share a group or project with another group, the target group can add more email domains to its list that are not in the list of the source group.
> Hence, this feature does not ensure that the current members always conform to the **Restrict membership by email domain** list.

## Prevent users from requesting access to a group

As a group Owner, you can prevent non-members from requesting access to
your group.

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **General**.
1. Expand the **Permissions and group features** section.
1. Clear the **Allow users to request access** checkbox.
1. Select **Save changes**.

> [!note]
> Disabling the **Allow users to request access** setting prevents new access requests.
> Existing pending requests are not removed and can still be approved or denied.

## Prevent project forking outside group

- Tier: Premium, Ultimate
- Offering: GitLab.com, GitLab Self-Managed, GitLab Dedicated

By default, projects in a group can be forked.
However, you can prevent the projects in a group from being forked outside of the current top-level group.

> [!note]
> Prevent forking outside the top-level group when possible to reduce potential avenues for bad actors.
> However, if you expect a lot of external collaboration, allowing forks outside the top-level group might be unavoidable.

Prerequisites:

- This setting is enabled on the top-level group only.
- All subgroups inherit this setting from the top-level group, and it cannot be
  changed at the subgroup level.

To prevent projects from being forked outside the group:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **General**.
1. Expand the **Permissions and group features** section.
1. Check **Prevent project forking outside current group**.
1. Select **Save changes**.

Existing forks are not removed.

## Prevent members from being added to projects in a group

- Tier: Premium, Ultimate
- Offering: GitLab.com, GitLab Self-Managed, GitLab Dedicated

As a group Owner, you can prevent any new project membership for all
projects in a group, allowing tighter control over project membership.

For example, if you want to lock the group for an [audit event](../../administration/compliance/audit_event_reports.md),
you can guarantee that project membership cannot be modified during the audit.

If group membership lock is enabled, the group Owner can still:

- Invite groups or add members to groups to give them access to projects in the **locked** group.
- Change the role of group members.

The setting does not cascade. Projects in subgroups observe the subgroup configuration, ignoring the parent group.

To prevent members from being added to projects in a group:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **General**.
1. Expand the **Permissions and group features** section.
1. Under **Membership**, select **Users cannot be added to projects in this group**.
1. Select **Save changes**.

After you lock the membership for a group:

- All users who previously had permissions can no longer add members to a group.
- API requests to add a new user to a project are not possible.
