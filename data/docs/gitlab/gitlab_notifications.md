<!-- Source: https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/user/profile/notifications.md -->
- Tier: Free, Premium, Ultimate
- Offering: GitLab.com, GitLab Self-Managed, GitLab Dedicated

Stay informed about what's happening in GitLab with email notifications.
You can receive updates about activity in issues, merge requests, epics, and designs.

For the tool that GitLab administrators can use to send messages to users, read
[Email from GitLab](../../administration/email_from_gitlab.md).

In GitLab 17.2 and later, [notifications are rate limited](../../rate_limits/non_configurable.md)
per 24 hours per project or group per user.

## Who receives notifications

When notifications are turned on for an issue, merge request, or epic, GitLab notifies you of actions
that happen there.

You might receive notifications for one of the following reasons:

- You participate in an issue, merge request, epic, or design. You become a participant when you comment
  or edit, or someone mentions your username.
- You've [turned on notifications in an issue, merge request, or epic](#issue-merge-request-and-epic-events).
- You've configured notifications for the [project](#change-level-of-project-notifications) or [group](#group-notifications).
- You're subscribed to group or project pipeline notifications through the pipeline emails [integration](../project/integrations/_index.md).

GitLab does not send a notification when:

- The account is a project bot.
- The account is a service account with default email address.
- The account is blocked (banned) or deactivated.
- An administrator has blocked notifications.

## Global notification settings

Your global notification settings are the default settings, unless you specify
different settings for a project or a group.
For example, you might want to be notified about all activity in a specific project.
For other projects, you only want to be notified when you are mentioned by name.

These notification settings apply only to you. They do not affect the notifications received by
anyone else.

### Edit notification settings

To edit your notification settings:

1. In the upper-right corner, select your avatar.
1. Select **Preferences**.
1. In the left sidebar, select **Notifications**.
1. In **Global notification email**, enter the email address your notifications are sent to.
   Defaults to your primary email address.
1. For **Global notification level**, select the default [notification level](#notification-levels)
   to apply to your notifications.
1. Select the **Receive notifications about your own activity** checkbox to receive
   notifications about your own activity. Not selected by default.

### Notification levels

To the right of each project and group you can select a notification level:

| Level           | Description |
|-----------------|-------------|
| **Global**      | Your default global settings apply. |
| **Watch**       | Receive notifications for most activity. |
| **Participate** | Receive notifications for items you [participate in](#who-receives-notifications). |
| **On mention**  | Receive notifications when someone [mentions](../discussions/_index.md#mentions) you in a description or a comment. |
| **Disabled**    | Receive no notifications. |
| **Custom**      | Receive notifications for items you [participate in](#who-receives-notifications), plus the [issue, merge request, and epic events](#issue-merge-request-and-epic-events) or [pipeline events](#cicd-pipeline-events) you select. Some events are sent only if you select them, even if you participate. |

### Notification scope

You can tune the scope of your notifications by selecting different notification levels for each
project and group.

Notification scope is applied from the broadest to most specific levels:

- Your global, or _default_, notification level applies if you
  have not selected a notification level for the project or group in which the activity occurred.
- Your group setting overrides your default setting.
- Your project setting overrides the group setting.

When you set the notification level to **Global** for a project or subgroup, it does not directly inherit your global notification settings.
Instead, it goes up the hierarchy and inherits the next non-global notification level that is configured, in the following order:

1. The project setting.
1. The parent group setting.
1. The ancestor groups' settings (going up the hierarchy).
1. The global notification setting as the final fallback setting.

For example, you set your default global notification setting to **Watch**, and your group and project notification levels as follows:

```mermaid
%%{init: { "fontFamily": "GitLab Sans", 'theme':'neutral' }}%%
flowchart TD
  accTitle: Notification hierarchy
  accDescr: Example of a group, subgroup, and project

    N[Default/global notification level set to Watch]
    N --> A
    A[Group A: Notification level set to Global]
    A-. Inherits Watch level .-> N
    A --> B[Subgroup B: Notification level set to Participate]
    B --> C[Project C: Notification level set to Global]
    C-. Inherits Participate level .-> B
```

Project C inherits the **Participate** notification level from subgroup B.
It does not inherit the **Watch** notification level from your global notification settings.

### Group notifications

You can select a notification level and email address for each group.

#### Change level of group notifications

To select a notification level for a group, use either of these methods:

1. In the upper-right corner, select your avatar.
1. Select **Preferences**.
1. In the left sidebar, select **Notifications**.
1. Locate the group in the **Groups** section.
1. Select the desired [notification level](#notification-levels).

Or:

1. In the top bar, select **Search or go to** and find your group.
1. Select the notification dropdown list, next to the bell icon ().
1. Select the desired [notification level](#notification-levels).

#### Change email address used for group notifications

You can select an email address to receive notifications for each group you belong to.
You can use group notifications, for example, if you work freelance, and want to keep email about clients' projects separate.

1. In the upper-right corner, select your avatar.
1. Select **Preferences**.
1. In the left sidebar, select **Notifications**.
1. Locate the group in the **Groups** section.
1. Select the desired email address.

### Change level of project notifications

To help you stay up to date, you can select a notification level for each project.

To select a notification level for a project, use either of these methods:

1. In the upper-right corner, select your avatar.
1. Select **Preferences**.
1. In the left sidebar, select **Notifications**.
1. Locate the project in the **Projects** section.
1. Select the desired [notification level](#notification-levels).

Or:

1. In the top bar, select **Search or go to** and find your project.
1. Select the notification dropdown list, next to the bell icon ().
1. Select the desired [notification level](#notification-levels).

<i class="fa-youtube-play" aria-hidden="true"></i>
To learn how to be notified when a new release is available, watch [Notification for releases](https://www.youtube.com/watch?v=qyeNkGgqmH4).

## Notification events

Notifications are sent for user, project, or group events, and for activity
on work items.

### User events

User notification events:

| Event                                    | Sent to | Details |
|------------------------------------------|---------|---------|
| Email changed                            | User    | Security email, always sent. |
| Group access level changed               | User    |         |
| New email address added                  | User    | Security email, sent to newly-added email address. |
| New email address added                  | User    | Security email, sent to primary email address. |
| New SSH key added                        | User    | Security email, always sent. |
| New user created                         | User    | Sent on user creation, except for OmniAuth (LDAP). |
| Password changed                         | User    | Security email, always sent when user changes their own password. |
| Password changed by administrator        | User    | Security email, always sent when an administrator changes the password of another user. |
| Personal access token has been revoked   | User    | Security email, always sent. |
| Personal access token has been rotated   | User    | Security email, always sent. |
| Personal access tokens expiring soon     | User    | Security email, always sent. |
| Personal access tokens have been created | User    | Security email, always sent. |
| Personal access tokens have expired      | User    | Security email, always sent. |
| SSH key has expired                      | User    | Security email, always sent. |
| Two-factor authentication turned off     | User    | Security email, always sent. |

### Project events

Project notification events:

| Event                               | Sent to                               | Details |
|-------------------------------------|---------------------------------------|---------|
| New release                         | Project members                       | Only sent when the  **Release is created** custom notification level is selected. |
| Project access expired              | Project members                       | Sent when user's access to a project expires in seven days. |
| Project access level changed        | Project members                       | Sent when a user's project access level is changed. |
| Project access tokens expiring soon | Direct project Owners and Maintainers | Security email, always sent. |
| Project deploy tokens expiring soon | Project Owners and Maintainers        | Security email, always sent. |
| Project moved                       | Project members                       | Sent for all notification levels except **Disabled**, or when the  **Project is moved** custom notification level is selected. |
| Project scheduled for deletion      | Project Owners                        | Sent when project is scheduled for deletion. |
| User added to project               | User                                  | Sent when user is added to project. |

### Group events

Group notification events:

| Event                             | Sent to             | Details |
|-----------------------------------|---------------------|---------|
| Group access expired              | Group members       | Sent when user's access to a group expires in seven days. |
| Group access tokens expiring soon | Direct Group Owners | Security email, always sent. |
| Group scheduled for deletion      | Group Owners        | Sent when group is scheduled for deletion. |
| User added to group               | User                | Sent when user is added to group. |
| New SAML/SCIM user provisioned    | User                | Sent when a user is provisioned through SAML/SCIM. |

### Issue, merge request, and epic events

Events generate notifications based on the [notification level](#notification-levels) selected.
Some notifications can be optionally turned on by selecting the **Custom** notification level, and selecting the desired events. You can also manually [subscribe to notifications](#subscribe-to-notifications-for-a-specific-issue-merge-request-or-epic)
for an epic, issue, or merge request.

By default, you don't receive notifications for issues, merge requests, or epics you create.
You can turn on [notifications about your own activity](#global-notification-settings).

Epic event notifications are sent for the following notification levels:

| Event       | Watch | Participate | On Mention | Subscribed | Custom   | Additional details |
|-------------|-------|-------------|------------|------------|----------|--------------------|
| Closed      | Yes   | Yes         |            | Yes        | Yes      |                    |
| New epic    | Yes   | Yes         | Yes        |            | Yes      | Sent when someone is mentioned by username in the description. |
| New comment | Yes   | Yes         | Yes        | Yes        | If **Comment is added** is selected | Also sent when someone is mentioned by username in the comment. |
| Reopened    | Yes   | Yes         |            | Yes        | Yes      |                    |

Issue event notifications are sent for the following notification levels:

| Event                        | Watch | Participate | On Mention | Subscribed | Custom   | Additional details |
|------------------------------|-------|-------------|------------|------------|----------|--------------------|
| Closed                       | Yes   | Yes         |            | Yes        | If **Issue is closed** is selected |                    |
| Due tomorrow                 |       | Yes         |            |            | If **Issue is due tomorrow** is selected | The notification is sent at 00:50 in the server's time zone (UTC for GitLab.com) for open issues with a due date of the next calendar day. |
| Milestone changed            | Yes   | Yes         |            | Yes        | Yes      |                    |
| Milestone removed            | Yes   | Yes         |            | Yes        | Yes      |                    |
| New issue                    | Yes   | Yes         | Yes        |            | If **Issue is created** is selected | Also sent when someone is mentioned by username in the description. |
| New comment                  | Yes   | Yes         | Yes        | Yes        | If **Comment is added** is selected | Also sent when someone is mentioned by username in the comment. |
| Title or description changed | Yes   |             | Yes        |            |          | Any new mentions by username. |
| Reassigned                   | Yes   | Yes         |            | Yes        | If **Issue is reassigned** is selected | Also sent to the previous assignee. |
| Reopened                     | Yes   | Yes         |            | Yes        | If **Issue is reopened** is selected |                    |

Merge request notifications are sent for the following notification levels:
