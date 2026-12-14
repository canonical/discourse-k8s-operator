---
myst:
  html_meta:
    "description lang=en": "Learn how to configure S3 in your Discourse charm deployment."
---

(how_to_configure_s3)=

# How to configure S3

Discourse can store uploaded files in an S3 bucket and serve its static assets
from there. The bucket is required to serve the uploaded files when you scale
the charm to more than one unit.

## Prerequisites

Have an existing S3 bucket, and an access key that can read and write it.

## Store uploads in S3

Enable S3 and set the endpoint, the bucket, its region, and the access key:

```
juju config discourse-k8s s3_enabled=true s3_endpoint=<S3_ENDPOINT> \
  s3_bucket=<BUCKET> s3_region=<REGION> s3_access_key_id=<ACCESS_KEY_ID> \
  s3_secret_access_key=<SECRET_ACCESS_KEY>
```

The `s3_endpoint` option defaults to `https://s3.amazonaws.com`. Leave it out
for AWS, and set it for another S3-compatible service.

The other options in the command are required. If one is missing, the charm
goes into the `blocked` status and names it, for example:

```{terminal}
:output-only:

's3_enabled' requires 's3_bucket'
```

While the charm copies the assets to the bucket, `juju status` shows the unit in
the `maintenance` status with the message `Running S3 migration`. In a test
deployment, the copy took 20 to 30 seconds. The unit then returns to `active`.
The charm repeats this step each time the Discourse configuration changes.

## Verify the S3 configuration

List the bucket with your S3 client. After the migration, the bucket contains
the static assets of Discourse, under `assets/`:

```{terminal}
:output-only:

assets/br/ace-editor-bundle-bd9fwf91.digested.js
assets/br/admin-i42rx1vm.digested.js
assets/br/browser-detect-47cf9e6d.js
assets/br/browser-update-91688f13.js
```

Files that users upload from then on are stored under `original/`.

By default, Discourse also writes a CORS rule to the bucket, which lets browsers
load files from the bucket on any origin. The `s3_install_cors_rule` option
controls whether Discourse writes the rule. The default is `true`.

## Store backups in S3

To store the backups that Discourse creates in a bucket, set `s3_backup_bucket`:

```
juju config discourse-k8s s3_backup_bucket=<BACKUP_BUCKET>
```

This option only sets where Discourse puts the backups that it creates itself.
Read {ref}`how_to_backup_and_restore` first: Discourse can't create these
backups with this charm at the moment.

## Serve assets through a CDN

To make browsers load the static assets directly from the bucket, or from a
content delivery network (CDN) in front of the bucket, set `s3_cdn_url` to
that URL:

```
juju config discourse-k8s s3_cdn_url=<CDN_URL>
```

The pages that Discourse serves then refer to the assets at that URL. For
example:

```{terminal}
:output-only:

href="http://discourse-uploads.s3.example.com/assets/gz/plugins/chat_main.CRjDzV-g92lt6ne.digested.js"
```

For more information about object storage in Discourse, see the upstream guide
[Configure an S3 compatible object storage provider for uploads](https://meta.discourse.org/t/configure-an-s3-compatible-object-storage-provider-for-uploads/148916).

For all the configuration options and their default values, see
{ref}`reference_configurations`.
