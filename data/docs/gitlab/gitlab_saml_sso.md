<!-- Source: https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/user/group/saml_sso/_index.md -->
- Tier: Premium, Ultimate
- Offering: GitLab.com

> [!note]
> For GitLab Self-Managed, see [SAML SSO for GitLab Self-Managed](../../../integration/saml.md).

Users can sign in to GitLab through their SAML identity provider.

[SCIM](scim_setup.md) synchronizes users with the group on GitLab.com.

- When you add or remove a user from the SCIM app, SCIM adds or removes the user
  from the GitLab group.
- If the user is not already a group member, the user is added to the group as part of the sign-in process.

You can configure SAML SSO for the top-level group only.

## Set up your identity provider

The SAML standard means that you can use a wide range of identity providers with GitLab. Your identity provider might have relevant documentation. It can be generic SAML documentation or specifically targeted for GitLab.

When setting up your identity provider, use the following provider-specific documentation
to help avoid common issues and as a guide for terminology used.

For identity providers not listed, you can refer to the [instance SAML notes on configuring an identity provider](../../../integration/saml.md#configure-saml-on-your-idp)
for additional guidance on information your provider may require.

GitLab provides the following information for guidance only.
If you have any questions on configuring the SAML app, contact your provider's support.

If you are having issues setting up your identity provider, see the
[troubleshooting documentation](#troubleshooting).

### Azure

To set up SSO with Azure as your identity provider:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **SAML SSO**.
1. Note the information on this page.
1. Go to Azure, [create a non-gallery application](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/overview-application-gallery#create-your-own-application), and [configure SSO for an application](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/add-application-portal-setup-sso). The following GitLab settings correspond to the Azure fields.

   | GitLab setting                           | Azure field                                    |
   | -----------------------------------------| ---------------------------------------------- |
   | **Identifier**                           | **Identifier (Entity ID)**                     |
   | **Assertion consumer service URL**       | **Reply URL (Assertion Consumer Service URL)** |
   | **GitLab single sign-on URL**            | **Sign on URL**                                |
   | **Identity provider single sign-on URL** | **Login URL**                                  |
   | **Certificate fingerprint**              | **Thumbprint**                                 |

1. You should set the following attributes:
   - **Unique User Identifier (Name ID)** to `user.objectID`.
     - **Name identifier format** to `persistent`. For more information, see how to [manage user SAML identity](#manage-user-saml-identity).
   - **Additional claims** to [supported attributes](#configure-assertions).

1. Make sure the identity provider is set to have provider-initiated calls
   to link existing GitLab accounts.

1. Optional. If you use [Group Sync](group_sync.md), customize the name of the
   group claim to match the required attribute.

<i class="fa-youtube-play" aria-hidden="true"></i>
View a demo of [SCIM provisioning on Azure using SAML SSO for groups](https://youtu.be/24-ZxmTeEBU). The `objectID` mapping is outdated in this video. Follow the instructions for [configuring Microsoft Entra ID for SCIM documentation](scim_setup.md#configure-microsoft-entra-id) instead.

For more information, see the [Azure configuration example](example_saml_config.md#azure-active-directory).

### Google Workspace

To set up Google Workspace as your identity provider:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **SAML SSO**.
1. Note the information on this page.
1. Follow the instructions for [setting up SSO with Google as your identity provider](https://support.google.com/a/answer/6087519?hl=en). The following GitLab settings correspond to the Google Workspace fields.

   | GitLab setting                           | Google Workspace field |
   |:-----------------------------------------|:-----------------------|
   | **Identifier**                           | **Entity ID**          |
   | **Assertion consumer service URL**       | **ACS URL**            |
   | **GitLab single sign-on URL**            | **Start URL**          |
   | **Identity provider single sign-on URL** | **SSO URL**            |

1. Google Workspace displays a SHA256 fingerprint when you retrieve the certificate. If you need to generate the SHA256 fingerprint later, see [calculate the fingerprint](troubleshooting.md#calculate-the-fingerprint).
1. Set these values:
   - For **Primary email**: `email`.
   - For **First name**: `first_name`.
   - For **Last name**: `last_name`.
   - For **Name ID format**: `EMAIL`.
   - For **NameID**: `Basic Information > Primary email`.
     For more information, see [supported attributes](#configure-assertions).

1. Make sure the identity provider is set to have provider-initiated calls
   to link existing GitLab accounts.

On the GitLab SAML SSO page, when you select **Verify SAML Configuration**, disregard
the warning that recommends setting the **NameID** format to `persistent`.

For more information, see the [Google Workspace configuration example](example_saml_config.md#google-workspace).

<i class="fa-youtube-play" aria-hidden="true"></i>
View a demo of [how to configure SAML with Google Workspaces and set up Group Sync](https://youtu.be/NKs0FSQVfCY).

### Okta

To set up SSO with Okta as your identity provider:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **SAML SSO**.
1. Note the information on this page.
1. Follow the instructions to [create a SAML application in Okta](https://developer.okta.com/docs/guides/create-an-app-integration/saml2/main/).

   The following GitLab settings correspond to the Okta fields.

   | GitLab setting                           | Okta field                                                     |
   | ---------------------------------------- | -------------------------------------------------------------- |
   | **Identifier**                           | **Audience URI**                                               |
   | **Assertion consumer service URL**       | **Single sign-on URL**                                         |
   | **GitLab single sign-on URL**            | **Login page URL** (under **Application Login Page** settings) |
   | **Identity provider single sign-on URL** | **Identity Provider Single Sign-On URL**                       |

1. Under the Okta **Single sign-on URL** field, select the **Use this for Recipient URL and Destination URL** checkbox.
1. Set these values:
   - For **Application username (NameID)**: **Custom** `user.getInternalProperty("id")`.
   - For **Name ID Format**: `Persistent`. For more information, see [manage user SAML identity](#manage-user-saml-identity).
   - For **email**: `user.email` or similar.
   - For additional **Attribute Statements**, see [supported attributes](#configure-assertions).

1. Make sure the identity provider is set to have provider-initiated calls
   to link existing GitLab accounts.

The Okta GitLab application available in the App Catalog only supports [SCIM](scim_setup.md). Support
for SAML is proposed in [issue 216173](https://gitlab.com/gitlab-org/gitlab/-/issues/216173).

<i class="fa-youtube-play" aria-hidden="true"></i>
For a demo of the Okta SAML setup including SCIM, see [Demo: Okta Group SAML & SCIM setup](https://youtu.be/0ES9HsZq0AQ).

For more information, see the [Okta configuration example](example_saml_config.md#okta).

### OneLogin

OneLogin supports its own [GitLab.com application](https://onelogin.service-now.com/support?id=kb_article&sys_id=08e6b9d9879a6990c44486e5cebb3556&kb_category=50984e84db738300d5505eea4b961913).

To set up OneLogin as your identity provider:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **SAML SSO**.
1. Note the information on this page.
1. If you use the OneLogin generic
   [SAML Test Connector (Advanced)](https://onelogin.service-now.com/support?id=kb_article&sys_id=b2c19353dbde7b8024c780c74b9619fb&kb_category=93e869b0db185340d5505eea4b961934),
   you should [use the OneLogin SAML Test Connector](https://onelogin.service-now.com/support?id=kb_article&sys_id=93f95543db109700d5505eea4b96198f). The following GitLab settings correspond
   to the OneLogin fields:

   | GitLab setting                                       | OneLogin field                   |
   | ---------------------------------------------------- | -------------------------------- |
   | **Identifier**                                       | **Audience**                     |
   | **Assertion consumer service URL**                   | **Recipient**                    |
   | **Assertion consumer service URL**                   | **ACS (Consumer) URL**           |
   | **Assertion consumer service URL (escaped version)** | **ACS (Consumer) URL Validator** |
   | **GitLab single sign-on URL**                        | **Login URL**                    |
   | **Identity provider single sign-on URL**             | **SAML 2.0 Endpoint**            |

1. For **NameID**, use `OneLogin ID`. For more information, see [manage user SAML identity](#manage-user-saml-identity).
1. Configure [required and supported attributes](#configure-assertions).
1. Make sure the identity provider is set to have provider-initiated calls
   to link existing GitLab accounts.

For more information, see the [OneLogin configuration example](example_saml_config.md#onelogin).

### Keycloak

To set up Keycloak as your identity provider:

1. In the top bar, select **Search or go to** and find your group.
1. In the left sidebar, select **Settings** > **SAML SSO**.
1. Note the information on this page.
1. Follow the instructions to [create a SAML client in Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_client-saml-configuration).

The following GitLab settings correspond to the Keycloak fields.

   | GitLab setting                           | Keycloak field                          |
   |:-----------------------------------------|:------------------------------------------------|
   | **Identifier**                           | **Client ID**                                   |
   | **Assertion consumer service URL**       | **Valid redirect URIs**                         |
   | **Assertion consumer service URL**       | **Assertion Consumer Service POST Binding URL** |
   | **GitLab single sign-on URL**            | **Home URL**                                    |

1. Configure your GitLab client in Keycloak.
   1. In Keycloak, go to **Clients** and select your GitLab client configuration.
   1. On the **Settings** tab, in the **SAML capabilities** section:
      1. Set the **Name ID format** to `persistent`.
      1. Turn on **Force name ID format**.
      1. Turn on **Force POST binding**.
      1. Turn on **Include AuthnStatement**.
   1. In the **Signature and Encryption** section, turn on **Sign documents**.
   1. On the **Keys** tab, make sure all sections are disabled.
   1. On the **Client scopes** tab:
      1. Select the client scope for GitLab. The name of the scope should look like `https://gitlab.com/groups/your-group-name-dedicated`.
      1. Select **Configure a new mapper**, and select **User Attribute** in the window that opens.
      1. On the **Add mapper** page, set the **Name**, **User Attribute**, and **SAML Attribute Name** fields to `email`.
      1. Select **Save**.
1. Retrieve client information from Keycloak.
   1. In the **Action** dropdown list, select **Download adapter config**.
   1. In the **Download adapter config** dialog, select **mod-auth-mellon** from the dropdown list.
   1. Select **Download**.
   1. Extract the downloaded archive and open `idp-metadata.xml`.
   1. Retrieve the identity provider single sign-on URL.
      1. Locate the `<md:SingleSignOnService>` tag.
      1. Note the value of the `Location` attribute.
   1. Retrieve the certificate fingerprint.
      1. Note the value of the `<ds:X509Certificate>` tag.
      1. Copy the value to a separate file and convert the value to [PEM format](https://www.ssl.com/guide/pem-der-crt-and-cer-x-509-encodings-and-conversions/#ftoc-heading-3). To do this, add `-----BEGIN CERTIFICATE-----` at the beginning of the file and `-----END CERTIFICATE-----` at the end of the file as new lines.
      1. [Calculate the fingerprint](troubleshooting.md#calculate-the-fingerprint).

### AWS IAM Identity Center

> [!note]
> AWS IAM Identity Center (formerly AWS Single Sign-On) is not a GitLab-tested identity provider.
> GitLab provides the following information based on customer-reported configurations.
> If you have questions about configuring the SAML integration in AWS IAM Identity Center,
> contact [AWS Support](https://aws.amazon.com/contact-us/).

AWS IAM Identity Center defaults to IdP-initiated login. To link your existing GitLab account,
you must configure SP-initiated login. For more information, see
[SP-initiated login](#sp-initiated-login).

To set up SSO with AWS IAM Identity Center as your identity provider:

1. On the top bar, select **Search or go to** and find your group.
1. Select **Settings** > **SAML SSO**, and note the values on this page.
1. In the AWS IAM Identity Center console,
   [set up a custom SAML 2.0 application](https://docs.aws.amazon.com/singlesignon/latest/userguide/customermanagedapps-set-up-your-own-app-saml2.html).
   When prompted for metadata values, enter the following:

   | GitLab setting                           | AWS IAM Identity Center field      |
   | ---------------------------------------- | ---------------------------------- |
   | **Assertion consumer service URL**       | **Application ACS URL**            |
   | **Identifier**                           | **Application SAML audience**      |

1. To enable SP-initiated sign-in, set the **Application start URL** to your
   **GitLab single sign-on URL** (on the GitLab **SAML SSO** settings page).

1. Under **Attribute mappings**, configure the following:

   | Attribute      | Value                | Format        |
   | -------------- | -------------------- | ------------- |
   | **Subject**    | `${user:email}`      | `unspecified` |
   | **email**      | `${user:email}`      | `unspecified` |
   | **first_name** | `${user:givenName}`  | `unspecified` |
   | **last_name**  | `${user:familyName}` | `unspecified` |

   > [!warning]
   > You must set the **Subject** (NameID) format to `unspecified`. Setting the format to `persistent` or `transient`
   > causes authentication errors for existing GitLab users attempting to link their accounts.

1. Under **IAM Identity Center SAML metadata**, copy the **IAM Identity Center sign-in URL**
   and download the certificate.

1. On your terminal, generate a SHA1 fingerprint from the
   downloaded certificate:

   ```shell
   openssl x509 -noout -fingerprint -sha1 -inform pem -in <path-to-downloaded-cert.pem>
   ```

1. In GitLab, on the group **SAML SSO** settings page, complete the following fields:
   - **Identity provider single sign-on URL**: Enter the **IAM Identity Center sign-in URL**.
   - **Certificate fingerprint**: Enter the SHA1 fingerprint value.

1. In AWS IAM Identity Center, assign users to the GitLab application.
   To link existing GitLab accounts, users must sign in from the **GitLab single sign-on URL**
   or the **Application start URL**.
