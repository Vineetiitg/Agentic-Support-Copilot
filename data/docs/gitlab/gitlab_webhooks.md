<!-- Source: https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/user/project/integrations/webhooks.md -->
- Tier: Free, Premium, Ultimate
- Offering: GitLab.com, GitLab Self-Managed, GitLab Dedicated

Webhooks connect GitLab to your other tools and systems through real-time notifications.
When important events happen in GitLab, webhooks send that information directly to your external applications.
Build automation workflows by reacting to merge requests, code pushes, and issue updates.

With webhooks, your team stays synchronized as changes occur:

- External issue trackers update automatically when GitLab issues change.
- Chat applications notify team members about pipeline completions.
- Custom scripts deploy applications when code reaches the main branch.
- Monitoring systems track development activity across your entire organization.

## Webhook events

Various events in GitLab can trigger webhooks. For example:

- Pushing code to a repository.
- Posting a comment on an issue.
- Creating a merge request.

## Webhook limits

GitLab.com enforces [webhook limits](../../gitlab_com/_index.md#webhooks), including:

- Maximum number of webhooks per project or group.
- Number of webhook calls per minute.
- Webhook timeout duration.

For GitLab Self-Managed, administrators can modify these limits.

### Push event limits

GitLab limits webhook triggers for push events that include multiple changes:

- Default limit: 3 branches or tags per push.
- Behavior when exceeded: No webhooks are triggered for the entire push event.
- Applies to: Both project webhooks and system hooks.
- Configuration: GitLab Self-Managed administrators can modify the `push_event_hooks_limit`
  setting through the application settings API.

If you frequently push multiple tags or branches simultaneously and need webhook
notifications, contact your GitLab administrator to increase this limit.

## Group webhooks

- Tier: Premium, Ultimate

Group webhooks are custom HTTP callbacks that send notifications for events across all projects in a group and its subgroups.

### Types of group webhook events

You can configure group webhooks to listen for:

- All events that occur in projects in the group and subgroups
- Group-specific events, including group member events, project events, and subgroup events

### Webhooks in both a project and a group

If you configure identical webhooks in both a group and a project in that group,
both webhooks are triggered for events in that project.
This allows for flexible event handling at different levels of your GitLab organization.

## Configure webhooks

Create and configure webhooks in GitLab to integrate with your project's workflow.
Use these features to set up webhooks that meet your specific requirements.

### Create a webhook

For new webhooks, use a signing token instead of a secret token. The signing token computes
an HMAC-SHA256 signature over the payload, so your endpoint can verify both the authenticity
and integrity of the request. The secret token only provides a plain-text value in a header,
which offers weaker guarantees. The secret token is not recommended for new webhooks.

Create a webhook to send notifications about events in your project or group.

Prerequisites:

- For project webhooks, you must have the Maintainer or Owner role for the project.
- For group webhooks, you must have the Owner role for the group.

To create a webhook:

1. In the top bar, select **Search or go to** and find your project or group.
1. In the left sidebar, select **Settings** > **Webhooks**.
1. Select **Add new webhook**.
1. In **URL**, enter the URL of the webhook endpoint.
   Use percent-encoding for special characters.
1. Optional. Enter a **Name** and **Description** for the webhook.
1. Optional. Configure request authentication. Use a signing token for stronger security:
   - **Signing token** (recommended): Select **Generate signing token**.
     Copy and save the token now because it is displayed only once.
     Your webhook endpoint can use this token to [verify the HMAC-SHA256 signature](#verify-the-signature).
   - **Secret token** (not recommended): Enter a token in the **Secret token** field.
     This token is sent as plain text in the `X-Gitlab-Token` HTTP header and provides weaker
     security guarantees than a signing token. Use the signing token instead for new webhooks.
1. In the **Trigger** section, select the events to trigger the webhook.
1. Optional. To send GitLab Duo flow lifecycle events to this webhook, under
   **GitLab Duo Agent Platform**, select the **Send Duo flow events to this webhook** checkbox.
   This section appears only where
   [GitLab Duo flow webhook callbacks](../../duo_agent_platform/flows/webhook_callbacks.md) are
   available.
1. Optional. To disable SSL verification, clear the **Enable SSL verification** checkbox.
1. Optional. Under **Delivery logging**, choose which deliveries GitLab records in **Recent events**:
   - To record successful deliveries, select **Log successful deliveries**.
     This checkbox is cleared by default.
   - To stop recording failed deliveries, clear **Log failed deliveries**.
     This checkbox is selected by default.

   For more information, see [turn delivery logs on or off for a webhook](#turn-delivery-logs-on-or-off-for-a-webhook).
1. Select **Add webhook**.

### Signing tokens

Use a signing token to verify that webhook payloads originate from GitLab and have not been tampered with.
Unlike the secret token, the signing token is
used to compute an HMAC-SHA256 signature over the payload. This means recipients can independently verify
both the authenticity and integrity of the received payload.

GitLab webhook delivery follows the [Standard Webhooks](https://www.standardwebhooks.com/)
specification. Every webhook request includes the `webhook-id` and `webhook-timestamp` headers.
When a signing token is configured, GitLab also includes the `webhook-signature` header with the
HMAC-SHA256 signature. Each signature has the format `v1,{base64_signature}`. The header might
contain multiple space-separated signatures. GitLab currently sends one signature, but this
might change in the future. The signature is computed over the string
`{message_id}.{timestamp}.{body}`, where:

- `{message_id}` is the value of the `webhook-id` header.
- `{timestamp}` is the value of the `webhook-timestamp` header.
- `{body}` is the raw JSON request body.

#### Verify the signature

To verify the signature in your webhook endpoint:

1. Retrieve the `webhook-id`, `webhook-timestamp`, and `webhook-signature` header values.
1. Split the `webhook-signature` value on spaces to get the list of signatures.
1. Construct the message string: `"{message_id}.{timestamp}.{body}"`.
1. Decode the signing token: strip the `whsec_` prefix, then base64-decode the remainder.
1. Compute the HMAC-SHA256 digest using the decoded key.
1. Encode the digest as base64 and prefix with `v1,`.
1. Check whether the computed signature matches any entry in the signature list.
   Use a constant-time comparison to prevent timing attacks.

Example in Ruby:

```ruby
require 'base64'
require 'openssl'

def valid_signature?(signing_token, message_id, timestamp, body, received_signatures)
  raw_key = Base64.strict_decode64(signing_token.delete_prefix('whsec_'))
  message = "#{message_id}.#{timestamp}.#{body}"
  digest = OpenSSL::HMAC.digest('sha256', raw_key, message)
  expected = "v1,#{Base64.strict_encode64(digest)}"
  received_signatures.split(' ').any? do |sig|
    ActiveSupport::SecurityUtils.secure_compare(expected, sig)
  end
end
```

Example in Python:

```python
import base64
import hashlib
import hmac

def valid_signature(signing_token, message_id, timestamp, body, received_signatures):
    raw_key = base64.b64decode(signing_token.removeprefix('whsec_'))
    message = f"{message_id}.{timestamp}.{body}".encode('utf-8')
    digest = hmac.new(raw_key, message, hashlib.sha256).digest()
    expected = "v1," + base64.b64encode(digest).decode('utf-8')
    return any(
        hmac.compare_digest(expected, sig)
        for sig in received_signatures.split(' ')
    )
```

#### Backward compatibility

The signing token works alongside the existing secret token. You can configure both on the same webhook:

- The `X-Gitlab-Token` header is still sent if a secret token is configured.
- The `webhook-signature` and `webhook-id` headers are sent if a signing token is configured.

To migrate an existing webhook using the secret token to a signing token without downtime, configure both tokens on the same
webhook during the transition. Update your receiver to verify the signature when `webhook-signature` is
present and fall back to the secret token otherwise.

Once your receiver handles signatures correctly, you can remove the secret token from the webhook settings.

#### Security considerations

To prevent replay attacks, validate that the timestamp in `webhook-timestamp` is recent before processing the payload.

The signing token is never returned by the API.

### Mask sensitive portions of webhook URLs

Mask sensitive portions of webhook URLs to enhance security.
Masked portions are replaced with configured values when webhooks are executed, are not logged, and
are encrypted at rest in the database.

To mask sensitive portions of a webhook URL:

1. In the top bar, select **Search or go to** and find your project or group.
1. In the left sidebar, select **Settings** > **Webhooks**.
1. In **URL**, enter the full URL of the webhook.
1. To define masked portions, select **Add URL masking**.
1. In **Sensitive portion of URL**, enter the part of the URL you want to mask.
1. In **How it looks in the UI**, enter the value to display instead of the masked portion.
   Variable names must contain only lowercase letters (`a-z`), numbers (`0-9`), or underscores (`_`).
1. Select **Save changes**.

The masked values appear hidden in the UI.
For example, if you've defined variables `path` and `value`, the webhook URL can look like this:

```plaintext
https://webhook.example.com/{path}?key={value}
```

### Custom headers

Add custom headers to webhook requests for authentication to external services.
You can configure up to 20 custom headers per webhook.

Custom headers must:

- Not override the values of delivery headers.
- Contain only alphanumeric characters, periods, dashes, or underscores.
- Start with a letter and end with a letter or number.
- Have no consecutive periods, dashes, or underscores.

Custom headers show in **Recent events** with masked values.

### Custom webhook template

Create a custom payload template for your webhook to control the data sent in the request body.

#### Create a custom webhook template

- For project webhooks, you must have the Maintainer or Owner role for the project.
- For group webhooks, you must have the Owner role for the group.

To create a custom webhook template:

1. Go to your webhook configuration.
1. Set a custom webhook template.
1. Ensure the template renders as valid JSON.

Use fields from the payload of an event in your template. For example:

- `{{build_name}}` for a job event
- `{{deployable_url}}` for a deployment event

To access nested properties, use periods to separate path segments.

#### Example custom webhook template

For this custom payload template:

```json
{
  "event": "{{object_kind}}",
  "project_name": "{{project.name}}"
}
```

The resulting request payload for a `push` event is:

```json
{
  "event": "push",
  "project_name": "Example"
}
```

Custom webhook templates cannot access properties in arrays.

### Filter push events by branch

Filter `push` events sent to your webhook endpoint by the branch name.
Use one of these filtering options:

- **All branches**: Receive push events from all branches.
- **Wildcard pattern**: Receive push events from branches that match a wildcard pattern.
- **Regular expression**: Receive push events from branches that match a regular expression (regex).

#### Use a wildcard pattern

To filter by using a wildcard pattern:

1. In the webhook configuration, select **Wildcard pattern**.
1. Enter a pattern.
   For example:
   - `*-stable` to match branches ending with `-stable`.
   - `production/*` to match branches in the `production/` namespace.

#### Use a regular expression

To filter by using a regular expression:

1. In the webhook configuration, select **Regular expression**.
1. Enter a regex pattern that follows the [RE2 syntax](https://github.com/google/re2/wiki/Syntax).

For example, to exclude the `main` branch, use:

```plaintext
^(?:.{0,3}|.{5,}|[^m].*|m[^a].*|ma[^i].*|mai[^n].*)$
```

### Configure webhooks to support mutual TLS

- Offering: GitLab Self-Managed

Configure webhooks to support mutual TLS by setting a global client certificate in PEM format.

Prerequisites:

- You must be a GitLab administrator.

To configure mutual TLS for webhooks:

1. Prepare a client certificate in PEM format.
1. Optional. Protect the certificate with a PEM passphrase.
1. Configure GitLab to use the certificate.

1. Edit `/etc/gitlab/gitlab.rb`:

   ```ruby
   gitlab_rails['http_client']['tls_client_cert_file'] = '<PATH TO CLIENT PEM FILE>'
   gitlab_rails['http_client']['tls_client_cert_password'] = '<OPTIONAL PASSWORD>'
   ```

1. Save the file and reconfigure GitLab:

   ```shell
   sudo gitlab-ctl reconfigure
   ```

1. Edit `docker-compose.yml`:

   ```yaml
   services:
     gitlab:
       restart: always
       hostname: 'gitlab.example.com'
       environment:
         GITLAB_OMNIBUS_CONFIG: |
            gitlab_rails['http_client']['tls_client_cert_file'] = '<PATH TO CLIENT PEM FILE>'
            gitlab_rails['http_client']['tls_client_cert_password'] = '<OPTIONAL PASSWORD>'
   ```

1. Save the file and restart GitLab:

   ```shell
   docker compose up -d
   ```

1. Edit `/home/git/gitlab/config/gitlab.yml`:

   ```yaml
   production: &base
     http_client:
       tls_client_cert_file: '<PATH TO CLIENT PEM FILE>'
       tls_client_cert_password: '<OPTIONAL PASSWORD>'
   ```

1. Save the file and restart GitLab:

   ```shell
   # For systems running systemd
   sudo systemctl restart gitlab.target

   # For systems running SysV init
   sudo service gitlab restart
   ```

After configuration, GitLab presents this certificate to the server during TLS handshakes for webhook connections.

### Configure firewalls for webhook traffic

Configure firewalls for webhook traffic based on how GitLab sends webhooks:

- Asynchronously from Sidekiq nodes (most common)
- Synchronously from Rails nodes (in specific cases)

Webhooks are sent synchronously from Rails nodes when you test or retry a webhook in the UI.

When configuring firewalls, ensure both Sidekiq and Rails nodes can send webhook traffic.
