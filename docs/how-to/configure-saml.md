---
myst:
  html_meta:
    "description lang=en": "Learn how to configure SAML in your Discourse charm deployment."
---

(how_to_configure_saml)=

# How to configure SAML

Discourse gets the details of your SAML identity provider from the
[saml-integrator](https://charmhub.io/saml-integrator) charm. This guide
deploys that charm, integrates it with Discourse, and checks the result.

## Prerequisites

Have a Discourse deployment that users reach over HTTPS, with its hostname
configured as described in {ref}`how_to_configure_hostname`. The charm only
accepts a SAML relation when `force_https` is enabled.

## Deploy the SAML Integrator

Deploy the charm:

```
juju deploy saml-integrator --channel=1/edge
```

Set the metadata URL and the entity ID of your identity provider:

```
juju config saml-integrator metadata_url=<IDP_METADATA_URL>
juju config saml-integrator entity_id=<IDP_ENTITY_ID>
```

Before you set them, `saml-integrator` is in the `blocked` status with the
message `invalid configuration: entity_id`.

## Enable HTTPS in Discourse

Make Discourse use HTTPS for its own URLs:

```
juju config discourse-k8s force_https=true
```

## Integrate Discourse with the SAML Integrator

Integrate the two charms:

```
juju integrate discourse-k8s saml-integrator
```

If `force_https` isn't enabled, the charm goes into the `blocked` status with
this message, and SAML stays off:

```{terminal}
:output-only:

A saml relation cannot be specified without 'force_https' being true
```

## Sync groups

To sync groups from the identity provider, set `saml_sync_groups` to a
comma-separated list of the group names:

```
juju config discourse-k8s saml_sync_groups=<GROUP_1>,<GROUP_2>
```

Set this option only after you integrate the charms. Without the relation,
the option blocks the charm.

Create the groups in Discourse first because the sync doesn't create them.
When a user signs in, Discourse adds the user to each listed group that the
identity provider sends in the `memberOf` attribute, and removes the user from
the listed groups that the identity provider no longer sends. Discourse doesn't
add the user to groups that aren't in the list.

For how the plugin handles groups, see the
[discourse-saml](https://github.com/discourse/discourse-saml) documentation.

## Verify the SAML configuration

Check the status of both applications:

```
juju status discourse-k8s saml-integrator
```

Both are `active`:

```{terminal}
:output-only:
:scroll:

Model               Controller          Cloud/Region        Version  SLA          Timestamp
discourse-tutorial  concierge-microk8s  microk8s/localhost  3.6.30   unsupported  10:32:38Z

App              Version   Status  Scale  Charm            Channel      Rev  Address        Exposed  Message
discourse-k8s    2026.7.7  active      1  discourse-k8s    latest/edge  333  10.152.183.81  no
saml-integrator            active      1  saml-integrator  1/edge       314  10.152.183.61  no

Unit                Workload  Agent  Address       Ports  Message
discourse-k8s/0*    active    idle   10.1.154.229
saml-integrator/0*  active    idle   10.1.154.240
```

Discourse now publishes its service provider metadata at
`https://<HOSTNAME>/auth/saml/metadata`, with `https://<HOSTNAME>` as its entity
ID. Use the metadata to register Discourse with your identity provider.
Discourse doesn't sign its authentication requests, so the identity provider
must accept unsigned requests from Discourse.

You don't need to enable the SAML plugin in the Discourse settings. The login
page offers SAML, and choosing it sends the browser to your identity provider.
After the sign-in there, a user who already has a Discourse account with the
same email address is logged in. A new user gets the sign-up form of Discourse,
filled in with the data from the identity provider.

```{note}
The `force_saml_login` option doesn't turn off the other ways to log in: users
can still log in with a username and a password. The option sets the
`DISCOURSE_SAML_FULL_SCREEN_LOGIN` setting of the SAML plugin, and it blocks the
charm if you enable it without the relation.
```

For all the configuration options and their default values, see
{ref}`reference_configurations`.
