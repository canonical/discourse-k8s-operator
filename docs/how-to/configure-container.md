---
myst:
  html_meta:
    "description lang=en": "Learn how to configure the Discourse charm container."
---

(how_to_configure_container)=

# How to configure the container

The charm has configuration options that change how Discourse behaves. This
guide covers cross-origin requests, developer access, and request throttling.

Set an option with `juju config discourse-k8s <OPTION>=<VALUE>`. Discourse
restarts to apply a change, so the site doesn't respond for about half a minute
afterwards.

## Restrict cross-origin requests

Three options control cross-origin resource sharing (CORS):

- `enable_cors` turns CORS on or off. The default is `true`.
- `cors_origin` is a comma-separated list of the origins that Discourse accepts
  cross-origin requests from. The default is an empty list.
- `augment_cors_origin` adds the origin of `external_hostname`, and of
  `s3_cdn_url` if you set it, to the list. The default is `true`.

With the default values, Discourse accepts cross-origin requests from its own
hostname only. To accept requests from another origin, add the origin to
`cors_origin`:

```
juju config discourse-k8s cors_origin=https://<TRUSTED_ORIGIN>
```

To check the result, send a request that names the origin and look at the CORS
headers of the response. The `<INGRESS_IP>` address is the one from
{ref}`how_to_configure_hostname`:

```
curl -s -D- -o /dev/null -H "Host: <HOSTNAME>" -H "Origin: https://<TRUSTED_ORIGIN>" http://<INGRESS_IP>/latest.json | grep -i "^access-control"
```

For an accepted origin, `Access-Control-Allow-Origin` repeats the origin:

```{terminal}
:output-only:

Access-Control-Allow-Credentials: true
Access-Control-Allow-Headers: Content-Type, Cache-Control, X-Requested-With, X-CSRF-Token, Discourse-Present, User-Api-Key, User-Api-Client-Id, Authorization
Access-Control-Allow-Methods: POST, PUT, GET, OPTIONS, DELETE
Access-Control-Allow-Origin: https://trusted.example.com
Access-Control-Max-Age: 7200
```

For any other origin, the header contains Discourse's own origin instead.

If you empty `cors_origin` and set `augment_cors_origin` to `false` while CORS
is enabled, no origin is left. The charm then goes into the `blocked` status
with this message, and Discourse keeps running:

```{terminal}
:output-only:

invalid CORS config, `augment_cors_origin` must be enabled or `cors_origin` must be non-empty
```

```{important}
Setting `cors_origin` to `*` accepts requests from every origin. See
{ref}`explanation_security` before you do so.
```

## Grant developer access

Set `developer_emails` to a comma-separated list of the email addresses of the
users who need developer-level access to Discourse:

```
juju config discourse-k8s developer_emails=<EMAIL>
```

## Set the throttle level

The `throttle_level` option sets how many requests Discourse accepts from one
IP address. The default is `none`, which turns the limit off.

| Level | Requests per IP in 10 seconds | Requests per IP in a minute |
|---|---|---|
| `none` | Not limited | Not limited |
| `permissive` | 100 | 1,000 |
| `strict` | 50 | 200 |

For example, apply the strictest limit:

```
juju config discourse-k8s throttle_level=strict
```

Discourse answers the requests over the limit with the HTTP status `429`. In a
test with `strict`, 80 requests sent in quick succession from one address got
50 responses with the status `200` and 30 with the status `429`. With `none`,
all 80 requests got the status `200`.

The limit doesn't apply to clients with a private IP address: the same 80
requests from a private address all got the status `200` with `strict`.

If you set a level that doesn't exist, the charm goes into the `blocked` status
with this message:

```{terminal}
:output-only:

throttle_level must be one of: none permissive strict
```

For the Discourse settings that the levels control, see the upstream page
[Available settings for global rate limits and throttling](https://meta.discourse.org/t/available-settings-for-global-rate-limits-and-throttling/78612).

For all the configuration options and their default values, see
{ref}`reference_configurations`.
