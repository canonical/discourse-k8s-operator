---
myst:
  html_meta:
    "description lang=en": "Learn how to secure your Discourse charm deployment with TLS, request limits, access control, updates, and monitoring."
---

(how_to_secure_deployment)=

# How to secure your deployment

This guide secures a Discourse deployment with the configuration options,
actions, and integrations of the charm and of the Nginx Ingress Integrator
charm. For the risks that each step addresses, see {ref}`explanation_security`.

Discourse restarts to apply a change to a configuration option of the charm, so
the site doesn't respond for about half a minute afterwards.

## Prerequisites

Have a Discourse deployment integrated with PostgreSQL, Valkey, and
[nginx-ingress-integrator](https://charmhub.io/nginx-ingress-integrator), with
its hostname configured as described in {ref}`how_to_configure_hostname`.

## Encrypt the traffic with TLS

Discourse serves HTTP only and leaves TLS to the ingress. Give the ingress a
certificate for the hostname of Discourse, then make Discourse use HTTPS.

### Give the ingress a certificate

The Nginx Ingress Integrator charm gets its certificate from a charm that
provides the `tls-certificates` interface. For example, the
[Self Signed X.509 Certificates](https://charmhub.io/self-signed-certificates)
charm issues certificates that browsers don't trust, which is enough for a test
deployment. For a public site, use a charm that gets the certificates from a
certificate authority, such as [lego](https://charmhub.io/lego).

Deploy the charm that provides the certificates:

```
juju deploy self-signed-certificates --channel=1/stable
```

Integrate it with the Nginx Ingress Integrator charm:

```
juju integrate nginx-ingress-integrator self-signed-certificates
```

If you already have a certificate, store it in a Kubernetes TLS secret in the
namespace of the model instead:

```
kubectl create secret tls <TLS_SECRET_NAME> -n <MODEL_NAME> \
  --cert=<CERTIFICATE_FILE> --key=<KEY_FILE>
```

Set the name of the secret in the Nginx Ingress Integrator charm. The
`tls-secret-name` option overrides the certificates from an integration:

```
juju config nginx-ingress-integrator tls-secret-name=<TLS_SECRET_NAME>
```

For more details, see the Nginx Ingress Integrator guide
[How to secure an Ingress with TLS](https://canonical.com/juju/docs/nginx-ingress-integrator-charm/latest/how-to/secure-an-ingress-with-tls/).

### Enable HTTPS in Discourse

Once the ingress serves HTTPS, make Discourse use HTTPS for its own URLs:

```
juju config discourse-k8s force_https=true
```

The charm sets the `force_https` site setting of Discourse. With the option
enabled, the `augment_cors_origin` option also adds the `https://` origin of the
hostname to the allowed CORS origins, instead of the `http://` one. The SAML
and the OAuth integrations require this option: without it, the charm goes into
the `blocked` status.

### Verify HTTPS

Send a request over HTTPS to the ingress. The `<INGRESS_IP>` address is the
one from {ref}`how_to_configure_hostname`:

```
curl -k --resolve <HOSTNAME>:443:<INGRESS_IP> https://<HOSTNAME>/srv/status
```

The `-k` option skips the verification of a self-signed certificate. Leave it
out for a certificate from a certificate authority. When the ingress serves
Discourse over HTTPS, the response is:

```{terminal}
:output-only:

ok
```

## Encrypt the email traffic

By default, Discourse upgrades the connection to the SMTP server with STARTTLS
only when the server offers it, and doesn't verify the certificate of the
server. Make Discourse verify the certificate:

```
juju config discourse-k8s smtp_openssl_verify_mode=peer
```

If the SMTP server accepts implicit TLS, usually on port `465`, use TLS from the
start of the connection, so that Discourse never sends the email or the
credentials without encryption:

```
juju config discourse-k8s smtp_force_tls=true smtp_port=465
```

Write `true` and `false` in lowercase for the TLS options. To check the
settings with a test email, see {ref}`how_to_configure_smtp`.

## Limit the request rate

Both Discourse and the ingress can limit the number of requests from one IP
address. Set the throttle level of Discourse to `permissive` or `strict`:

```
juju config discourse-k8s throttle_level=strict
```

Discourse answers the requests over the limit with the HTTP status `429`. The
limit doesn't apply to clients with a private IP address. For the limits of
each level, see {ref}`how_to_configure_container`.

To limit the requests at the ingress, set the number of requests per second
that the ingress accepts from one IP address. The ingress accepts bursts of up
to five times this number, and answers the requests over the limit with the
HTTP status `503`:

```
juju config nginx-ingress-integrator limit-rps=<REQUESTS_PER_SECOND>
```

<!-- vale Canonical.400-Enforce-inclusive-terms = NO -->
<!-- limit-whitelist is the name of the configuration option -->

To exempt trusted clients from the ingress limit, set `limit-whitelist` to a
comma-separated list of their IP ranges, in CIDR notation:

```
juju config nginx-ingress-integrator limit-whitelist=<CIDR_1>,<CIDR_2>
```

<!-- vale Canonical.400-Enforce-inclusive-terms = YES -->

## Restrict cross-origin requests

With the default values, Discourse accepts cross-origin requests from its own
hostname only. Add only the trusted origins to `cors_origin`, and don't set it
to `*`, which accepts requests from every origin. See
{ref}`how_to_configure_container` for the CORS options.

If you don't use single sign-on or another integration that needs cross-origin
requests to Discourse, turn CORS off:

```
juju config discourse-k8s enable_cors=false
```

## Filter requests with a web application firewall

The Nginx Ingress Integrator charm can filter the requests to Discourse with
the [OWASP ModSecurity](https://www.modsecurity.org/) web application firewall
and its core rule set. Enable it:

```
juju config nginx-ingress-integrator owasp-modsecurity-crs=true
```

The rule set can block legitimate requests. After you enable it, check the
main user flows, such as signing in, posting, and uploading files. To adjust
the rules, see the Nginx Ingress Integrator guide
[How to enable the OWASP ModSecurity web application firewall](https://canonical.com/juju/docs/nginx-ingress-integrator-charm/latest/how-to/enable-owasp-modsecurity/).

## Control the access to Discourse

Discourse accounts with administrator or developer access can change every
setting of the site. Juju users with access to the model can read the
credentials that the charm uses, and depending on their access level, create
such accounts.

### Sign in through an identity provider

To let users sign in with the accounts of your organization, integrate
Discourse with a SAML identity provider, as described in
{ref}`how_to_configure_saml`, or with an OAuth provider such as
[Hydra](https://charmhub.io/hydra). Hydra is part of the
[Canonical Identity Platform](https://canonical-identity.readthedocs-hosted.com/tutorial/canonical-identity-platform/):

```
juju integrate discourse-k8s hydra
```

Both integrations require `force_https`. Discourse links the account from the
identity provider to the Discourse account with the same email address, so use
an identity provider that verifies the email addresses of its users. Users can
still log in with a username and a password, even with the `force_saml_login`
option enabled.

### Protect the administrator accounts

The `create-user` action returns a generated password, and Juju keeps the
password in the results of the action. Change the password after the first
sign-in.

Grant administrator access only to the users who need it. To make an existing
user an administrator, run the `promote-user` action:

```
juju run discourse-k8s/0 promote-user email=<EMAIL>
```

The `developer_emails` option grants developer-level access to the listed
users. Keep the list short, and reset the option when nobody needs this access:

```
juju config discourse-k8s --reset developer_emails
```

### Restrict the access to the model

The charm takes the SMTP password and the S3 secret access key as
configuration options, so `juju config discourse-k8s` shows them to the users
of the model. Users who can run actions or connect to the Discourse container
with `juju ssh` can also create administrator accounts and read the whole
database through the {ref}`Rails console <how_to_access_the_rails_console>`.

List the users of the model and their access levels:

```
juju show-model <MODEL_NAME>
```

The `users` section of the output shows the `access` level of each user.
Revoke the access of the users who don't operate Discourse:

```
juju revoke <USER> read <MODEL_NAME>
```

For the access levels, see {ref}`juju:manage-user-access`.

## Keep the deployment up to date

Each charm revision includes the security fixes of Discourse and of its
dependencies. Refresh the charm regularly, as described in
{ref}`how_to_upgrade`:

```
juju refresh discourse-k8s
```

Refresh the charms that Discourse is integrated with, such as the Nginx Ingress
Integrator charm, and upgrade Juju as well, to get their security fixes.

## Monitor the deployment

To detect unusual behavior, integrate Discourse with the
[Canonical Observability Stack](https://charmhub.io/topics/canonical-observability-stack).
Send the metrics to Prometheus, the logs to Loki, and the dashboard to Grafana:

```
juju integrate discourse-k8s prometheus-k8s
juju integrate discourse-k8s loki-k8s
juju integrate discourse-k8s grafana-k8s
```

If the stack runs in another model, integrate Discourse with the offers of that
model instead. The charm includes an alert rule that fires when Prometheus can
no longer reach Discourse. For the integrations, see
{ref}`reference_integrations`.

## Back up the data

To recover from a loss or a corruption of data, back up the database and the
uploads regularly, as described in {ref}`how_to_backup_and_restore`.

For all the configuration options and their default values, see
{ref}`reference_configurations`.
