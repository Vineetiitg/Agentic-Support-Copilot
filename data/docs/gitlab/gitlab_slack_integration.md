<!-- Source: https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/user/project/integrations/gitlab_slack_application.md -->
- Tier: Free, Premium, Ultimate
- Offering: GitLab.com, GitLab Self-Managed, GitLab Dedicated

> [!note]
> For administrator documentation, see [GitLab for Slack app administration](../../../administration/settings/slack_app.md).

The GitLab for Slack app is a native Slack app that provides [slash commands](#slash-commands), [notifications](#slack-notifications),
and the [GitLab Duo integration](#gitlab-duo) in your Slack workspace. GitLab links your Slack user
with your GitLab user so that any command you run in Slack is run by your linked GitLab user.

On GitLab.com, you can install the app from the
[Slack Marketplace](https://slack.com/marketplace/A676ADMV5-gitlab).

## Install the GitLab for Slack app

You can install the GitLab for Slack app on a top-level group, a subgroup, or a project:

- To use slash commands and notifications, install the app on any group or project.
- To also use GitLab Duo in Slack, install the app on a top-level group.
  A subgroup or project install does not turn on GitLab Duo in Slack.

You can start from the settings of the group or project, or from the GitLab for Slack page.

Prerequisites:

- You must have the [appropriate permissions to add apps to your Slack workspace](https://slack.com/help/articles/202035138-Add-apps-to-your-Slack-workspace).
- On GitLab Self-Managed, an administrator must [turn on the integration](../../../administration/settings/slack_app.md).

### Install from the group or project settings

Prerequisites:

- To use GitLab Duo in Slack, you must have the Owner role for the top-level group.

To install the GitLab for Slack app from the project or group settings:

1. In the top bar, select **Search or go to** and find your project or group.
   To use GitLab Duo in Slack, find a top-level group.
1. In the left sidebar, select **Settings** > **Integrations**.
1. Select **GitLab for Slack app**.
1. Select **Install GitLab for Slack app**. You're redirected to the Slack confirmation page.
1. On the Slack confirmation page:
   1. Optional. If you're signed in to more than one Slack workspace, in the upper right,
      from the dropdown list, select the workspace you want to install the app in.
      On GitLab Self-Managed and GitLab Dedicated, an administrator must first
      [enable support for multiple workspaces](../../../administration/settings/slack_app.md#enable-support-for-multiple-workspaces) for the dropdown list to appear.
   1. Select **Allow**.

When you install the app for a group, the integration is also turned on for all subgroups and
projects in the group that don't already have the integration configured.
Subgroups and projects that already have the integration configured are not affected,
but can use the inherited settings at any time.
For more information, see [manage group default settings for a project integration](_index.md#manage-group-default-settings-for-a-project-integration).
Each project gets a project-specific alias based on its project path, which you can use in
[slash commands](#slash-commands).

The first top-level group that installs the app
for a Slack workspace becomes the GitLab Duo group of that workspace.
All GitLab Duo sessions from the Slack workspace run in this group
and use its GitLab Duo settings and credits.
For more information, see [choose where GitLab Duo runs](#choose-where-gitlab-duo-runs).

### Install from the GitLab for Slack page

To install the GitLab for Slack app from the GitLab for Slack page:

1. Go to the GitLab for Slack page at `https://gitlab.example.com/-/profile/slack/edit`.
1. From the dropdown list, select the top-level group or project to install the app in.
   To use GitLab Duo in Slack, select a top-level group.
1. Select **Continue**. You're redirected to the Slack confirmation page.
1. On the Slack confirmation page:
   1. Optional. If you're signed in to more than one Slack workspace, in the upper right,
      from the dropdown list, select the workspace you want to install the app in.
      On GitLab Self-Managed and GitLab Dedicated, an administrator must first
      [enable support for multiple workspaces](../../../administration/settings/slack_app.md#enable-support-for-multiple-workspaces) for the dropdown list to appear.
   1. Select **Allow**.

A top-level group is available in the dropdown list when:

- You have the Owner role for the group.
- The group is not archived or scheduled for deletion.
- The group does not have the GitLab for Slack app yet, of its own or inherited.
  To change an existing installation, [install the app from the group settings](#install-from-the-group-or-project-settings).

The dropdown list shows up to 100 groups.
If your group is not listed, install the app from the group settings instead.

### Install from the Slack Marketplace

- Tier: Free, Premium, Ultimate
- Offering: GitLab.com

To install the GitLab for Slack app from the Slack Marketplace:

1. Go to the [GitLab for Slack page](https://gitlab.com/-/profile/slack/edit).
1. Select where to install the app, and approve it in Slack, as described in
   [install from the GitLab for Slack page](#install-from-the-gitlab-for-slack-page).

### Effect on the Slack notifications integration

The deprecated [Slack notifications](slack.md) integration is hidden from the list of
integrations in a project's settings when all of the following are true:

- The GitLab for Slack app is available on the instance.
- The project has no Slack notifications integration, including one that is turned off
  or inherited from a group.
- No Slack notifications integration exists for the instance.

Hiding affects only the list. Projects that have Slack notifications configured still
see it in the list and keep receiving notifications.

## Reinstall the GitLab for Slack app

When GitLab releases new features for the GitLab for Slack app, you might have to reinstall the app to use these features.
The app uses
[granular permissions](https://medium.com/slack-developer-blog/more-precision-less-restrictions-a3550006f9c3).
Although functionality has not changed, you should reinstall the app.

To reinstall the GitLab for Slack app:

1. In the top bar, select **Search or go to** and find your project or group.
1. In the left sidebar, select **Settings** > **Integrations**.
1. Select **GitLab for Slack app**.
1. Select **Reinstall GitLab for Slack app**. You're redirected to the Slack confirmation page.
1. On the Slack confirmation page:
   1. Optional. If you're signed in to more than one Slack workspace, in the upper right,
      from the dropdown list, select the workspace you want to reinstall the app in.
      On GitLab Self-Managed and GitLab Dedicated, an administrator must first
      [enable support for multiple workspaces](../../../administration/settings/slack_app.md#enable-support-for-multiple-workspaces) for the dropdown list to appear.
   1. Select **Allow**.

The GitLab for Slack app is updated for all projects that use the integration.

Alternatively, you can [configure the integration](https://about.gitlab.com/solutions/slack/) again.

## GitLab Duo

- Tier: Premium, Ultimate
- Offering: GitLab.com, GitLab Self-Managed, GitLab Dedicated

> [!note]
> If you use multiple Slack installations without Slack Enterprise Grid, Slack rate limits GitLab Duo to 15 conversation objects in each minute.
> This prevents the integration from functioning because a single invocation requests 50 messages from the channel history to use as context.
> To avoid rate limits for GitLab Duo in Slack, keep all of your Slack workspaces in a single Enterprise Grid organization.

You can interact with [GitLab Duo](../../gitlab_duo/_index.md) directly from Slack by mentioning the
GitLab bot in any channel or thread where the bot is present. GitLab Duo reads the full
conversation thread and recent channel history as context, runs a flow, and posts the
result back to the Slack thread.

For example, you can ask GitLab Duo to do the following:

- Turn a conversation into a GitLab issue.
- Search for existing issues or merge requests.
- Summarize a discussion thread.
- Answer questions about your projects.
- Search the web for public information, such as release notes or security advisories.
  For more information, see [search the web](#search-the-web).

Each interaction runs a GitLab Duo Agent session and consumes GitLab Credits.
All sessions from a Slack workspace run in one top-level group,
the [GitLab Duo group of the workspace](#choose-where-gitlab-duo-runs).
The sessions use the GitLab Duo settings of that group and, on GitLab.com, its GitLab Credits.
GitLab Duo acts with the permissions of the person who mentions it.

When mentioned in a channel, the agent reads recent messages from that channel as context for its response.
Messages posted after the one it is responding to are not included.

GitLab Duo also reads audio and video clips that are recorded in Slack, including clips in direct messages.
Audio and video files that you upload are not read.
GitLab Duo uses the transcript that Slack creates for each clip.
For longer clips, Slack provides only the start of the transcript, so GitLab Duo reads only that part.
If Slack cannot transcribe a clip, GitLab Duo receives a note that you sent a clip, but not the content of the clip.
If Slack takes longer than about two minutes to transcribe a clip, GitLab Duo receives a note that the transcript is not ready yet.

After users interact with GitLab Duo, it creates an agent session that is visible only to the person who invoked it.

> [!note]
> When you mention the GitLab bot in a thread, the full conversation content
> (including messages from all participants) is sent to a large language model (LLM)
> to generate a response. Do not share sensitive information in threads where you
> mention GitLab Duo.

### Set up GitLab Duo in Slack

An Owner of a top-level group sets up GitLab Duo in Slack once for each Slack workspace.
After that, members of the group who meet the [prerequisites](#use-gitlab-duo-in-slack) can mention GitLab Duo in Slack.
Each user [connects their own GitLab account](#use-gitlab-duo-in-slack)
the first time they mention GitLab Duo.
For existing installations, [reinstall the GitLab for Slack app](#reinstall-the-gitlab-for-slack-app)
to grant the additional permissions required for GitLab Duo.

> [!note]
> GitLab Duo in Slack does not work in groups that
> [restrict access by IP address](../../group/access_and_permissions.md#restrict-group-access-by-ip-address),
> or in their subgroups and projects.
> Requests start from Slack servers, so GitLab cannot check the IP address of the user
> against the allowlist, and refuses the session.
> For more information, see [issue 639778](https://gitlab.com/gitlab-org/gitlab/-/work_items/639778).

Prerequisites:

- You must have the Owner role for a top-level group.
- [Turn on GitLab Duo](../../gitlab_duo/turn_on_off.md) and the
  [GitLab Duo Agent Platform](../../duo_agent_platform/turn_on_off.md#turn-gitlab-duo-agent-platform-on-or-off)
  in the top-level group.

To set up GitLab Duo in Slack:

1. [Install the GitLab for Slack app](#install-the-gitlab-for-slack-app) on the top-level group.
1. In the top bar, select **Search or go to** and find your top-level group.
1. In the left sidebar, select **Settings** > **Integrations**.
1. Select **GitLab for Slack app**.
1. In the **GitLab Duo** section, if GitLab Duo is off for the Slack workspace, turn the toggle on.
   If GitLab Duo cannot answer in Slack, the section lists the settings to fix.

On GitLab Self-Managed, when an administrator installs the app for the instance,
only an administrator can
[choose the GitLab Duo group of that Slack workspace](#choose-the-gitlab-duo-group-of-the-instance-workspace).

### Choose where GitLab Duo runs

Each Slack workspace has one GitLab Duo group: the top-level group where its GitLab Duo sessions run.
Until a group is chosen, GitLab Duo is off for the workspace.
When someone mentions GitLab Duo, the reply says who can turn it on.

The first top-level group that installs the GitLab for Slack app becomes the GitLab Duo group.
This happens only if the Slack workspace does not have a GitLab Duo group yet.
Installing the app on a subgroup or project does not choose a GitLab Duo group.
Reinstalling the app never moves GitLab Duo to another group.

#### Turn GitLab Duo on or off for a Slack workspace

Prerequisites:

- You must have the Owner role for the top-level group.
- The Slack workspace must be connected to the group.
  To connect it, [install the GitLab for Slack app](#install-the-gitlab-for-slack-app) on the group.

To turn GitLab Duo on or off for a Slack workspace:

1. In the top bar, select **Search or go to** and find your top-level group.
1. In the left sidebar, select **Settings** > **Integrations**.
1. Select **GitLab for Slack app**.
1. In the **GitLab Duo** section, turn the toggle for the Slack workspace on or off.
   To turn GitLab Duo off, select **Turn off GitLab Duo** to confirm.

If GitLab Duo cannot answer in Slack, the section lists the settings to fix in the group.

Turning off GitLab Duo affects only new mentions in Slack.
Sessions that already run continue, and GitLab Duo in GitLab is not affected.

A Slack workspace has only one GitLab Duo group.
If another group already runs GitLab Duo for the workspace, the **GitLab Duo** section says so.
The section names that group only if you can view it.
To move GitLab Duo to your group, an Owner of the other group must turn it off first.

GitLab Duo turns off for the Slack workspace when the GitLab Duo group:

- Is archived or scheduled for deletion.
- Is transferred and is no longer a top-level group.
- No longer has an installation of the GitLab for Slack app for the workspace, in the group or
  in any of its subgroups or projects.
  On GitLab Self-Managed and GitLab Dedicated, if an administrator installed the app for the instance,
  the group the administrator chose does not need an installation of its own.

The GitLab for Slack app settings of subgroups and projects show where GitLab Duo runs for their
Slack workspace, and who can change it.
Notification and slash command settings are not affected.

#### Choose the GitLab Duo group of the instance workspace

- Offering: GitLab Self-Managed

When an administrator installs the GitLab for Slack app for the instance, only an administrator
chooses the GitLab Duo group of that Slack workspace.
Installing the app on a group does not choose the GitLab Duo group of that Slack workspace.

Prerequisites:

- You must be an administrator.

To choose the GitLab Duo group of the Slack workspace installed for the instance:

1. In the upper-right corner, select **Admin**.
1. In the left sidebar, select **Settings** > **Integrations**.
1. Select **GitLab for Slack app**.
1. In the **GitLab Duo** section, from the **Choose a top-level group** dropdown list, select a group.
1. Select **Turn on GitLab Duo**.

To move GitLab Duo to another group, select the other group, then select **Move GitLab Duo**.
To turn GitLab Duo off, select **Turn off GitLab Duo**, then select **Turn off GitLab Duo** again to confirm.

### Use GitLab Duo in Slack

> [!flag]
> The availability of the Guest role requirement, of access to other conversations
> in public channels, and of the mention in the reply is controlled by feature flags.
> For more information, see the history.

Each user must connect their own GitLab account the first time they mention GitLab Duo.
Without a linked account, GitLab Duo does not run your request.

Prerequisites:
