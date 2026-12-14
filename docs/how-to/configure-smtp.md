---
myst:
  html_meta:
    "description lang=en": "Learn how to configure SMTP in your Discourse charm deployment."
---

(how_to_configure_smtp)=

# How to configure SMTP

Discourse sends its email through an SMTP server. Configure the connection to
your SMTP server with the charm's `smtp_*` configuration options. Discourse
restarts to apply a change, so the site doesn't respond for about half a minute
afterwards.

## Set the SMTP server

Set `smtp_address` to the hostname or IP address of the SMTP server, and
`smtp_domain` to the domain name that Discourse gives when it greets the SMTP
server. The `smtp_port` option defaults to `587`. Set it if your server uses
another port:

```
juju config discourse-k8s smtp_address=<SMTP_HOST> \
  smtp_port=<SMTP_PORT> smtp_domain=<DOMAIN>
```

These options don't set the sender address of the emails. Discourse takes it
from its `notification email` site setting, which is
`noreply@unconfigured.discourse.org` until an administrator changes it in the
Discourse settings.

## Set the credentials

If the server asks for authentication, set `smtp_authentication` to the method
that the server uses: `login`, `plain`, or `cram_md5`. The default is `none`.
Set the credentials with `smtp_username` and `smtp_password`:

```
juju config discourse-k8s smtp_authentication=login \
  smtp_username=<USERNAME> smtp_password=<PASSWORD>
```

## Configure TLS

Three options control the encryption of the connection:

- `smtp_enable_start_tls` upgrades the connection with STARTTLS when the server
  offers it. The default is `true`. If the server doesn't offer STARTTLS,
  Discourse sends the email, and the credentials, without encryption.
- `smtp_force_tls` uses TLS from the start of the connection (implicit TLS). The
  default is `false`.
- `smtp_openssl_verify_mode` sets whether Discourse verifies the certificate of
  the server. The default, `none`, skips the verification. Set `peer` to verify
  the certificate.

Write `true` and `false` in lowercase. The two TLS switches are strings, and
Discourse treats any other spelling as enabled. For example,
`smtp_force_tls=False` turns implicit TLS on, and `smtp_enable_start_tls=False`
leaves STARTTLS on.

For example, verify the certificate of the server:

```
juju config discourse-k8s smtp_openssl_verify_mode=peer
```

With `peer`, Discourse refuses a server whose certificate it can't verify, such
as a self-signed certificate. The test email of the next section then fails
with the message `certificate verify failed`.

## Send a test email

Discourse has a task that sends a test email with the current settings. Run the
task in the Discourse container:

```
juju ssh --container discourse discourse-k8s/0 "pebble exec --context=discourse --user=_daemon_ -w=/srv/discourse/app/ -- /srv/discourse/app/bin/bundle exec rake emails:test[<EMAIL>]"
```

The task starts by printing the settings that it uses. If the SMTP server
accepts the email, the task prints:

```{terminal}
:output-only:

Testing sending to email@example.com using smtp.example.com:1587, username:discourse@example.com with login auth.
SMTP server connection successful.
Sending to email@example.com…
Mail accepted by SMTP server.
Message-ID: 3e5fba23-1317-4ff2-b4c6-2b8e537a68eb@discourse-k8s
```

If the task can't send the email, it prints an `ERROR` section with the cause
and a `SOLUTION` section with advice. For example, when nothing accepts
connections on the configured port:

```{terminal}
:output-only:

Testing sending to email@example.com using 192.0.2.10:2525, username:discourse@example.com with login auth.
==================================== ERROR =====================================
Connection to port 2525 failed:
Errno::ECONNREFUSED: Connection refused - connect(2) for "192.0.2.10" port 2525
=================================== SOLUTION ===================================
Your server has outgoing SMTP traffic blocked, or your connection attempt is explicitly blocked by your network.

If you are using a external SMTP service (such as Mailgun or Sendgrid),
review their service documentation to find an alternative port such as 2525.
================================================================================
```

If `smtp_address` isn't set, Discourse doesn't use SMTP, and the task fails
with `UNKNOWN ERROR!` and a `NoMethodError`.

For more ways to find the cause of a delivery problem, see the upstream guide
[Troubleshoot email on a new Discourse install](https://meta.discourse.org/t/troubleshoot-email-on-a-new-discourse-install/16326).

For all the configuration options and their default values, see
{ref}`reference_configurations`.
