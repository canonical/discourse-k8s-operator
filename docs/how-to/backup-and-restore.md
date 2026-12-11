---
myst:
  html_meta:
    "description lang=en": "Learn how to back up and restore your Discourse charm deployment."
---

(how_to_backup_and_restore)=

# How to back up and restore Discourse

Back up Discourse by backing up its PostgreSQL database, with the backup
actions of [Charmed PostgreSQL K8s](https://charmhub.io/postgresql-k8s) or
[Charmed PostgreSQL](https://charmhub.io/postgresql).

````{warning}
Don't rely on the backup feature that is built into Discourse, which upstream
describes in
[Create, download, and restore a backup of your Discourse database](https://meta.discourse.org/t/create-download-and-restore-a-backup-of-your-discourse-database/122710/1).
It doesn't work with this charm. The Discourse image has the PostgreSQL 14
client, which refuses to dump the PostgreSQL 16 database that the charm uses,
so every backup fails with these messages:

```{terminal}
:output-only:

pg_dump: error: server version: 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1); pg_dump version: 14.24 (Ubuntu 14.24-0ubuntu0.22.04.1)
pg_dump: error: aborting because of server version mismatch
```

A backup that is started from the admin interface fails in the same way, and
Discourse sends the administrators a "Backup failed" message.
````

This guide assumes that S3 is configured (see {ref}`how_to_configure_s3`).
Running the Discourse charm without S3 is not recommended. Without S3, the
Discourse charm doesn't work with more than one unit, and data can be lost when
the workload container restarts.

## Back up the PostgreSQL database

If the restored Discourse can use the same S3 bucket, you only need to back up
the database. The commands in this section use the `postgresql-k8s` application
from the tutorial.

Charmed PostgreSQL stores its backups in S3-compatible storage, and reaches the
storage through the [S3 Integrator](https://charmhub.io/s3-integrator) charm.
The backup tool needs a storage endpoint that uses TLS.

Deploy S3 Integrator:

```
juju deploy s3-integrator --channel=1/stable
```

Give it the access key of the storage:

```
juju run s3-integrator/leader sync-s3-credentials access-key=<ACCESS_KEY> secret-key=<SECRET_KEY>
```

Set the endpoint and the region of the storage, the bucket, and the path of the
backups in the bucket:

```
juju config s3-integrator endpoint=<S3_ENDPOINT> bucket=<BUCKET> path=<PATH> region=<REGION>
```

Integrate S3 Integrator with PostgreSQL:

```
juju integrate s3-integrator postgresql-k8s
```

When both applications are `active`, create a backup:

```
juju run postgresql-k8s/leader create-backup
```

The action reports the result:

```{terminal}
:output-only:

backup-status: backup created
```

List the backups:

```
juju run postgresql-k8s/leader list-backups
```

The new backup has the status `finished`:

```{terminal}
:output-only:
:scroll:

backups: |-
  Storage bucket name: pg-backups
  Backups base path: /postgresql/backup/

  backup-id            | action              | status   | reference-backup-id  | LSN start/stop          | start-time           | finish-time          | timeline | backup-path
  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  2026-12-09T10:35:30Z | full backup         | finished | None                 | 0/7000028 / 0/70039C0   | 2026-12-09T10:35:30Z | 2026-12-09T10:35:48Z | 2        | /discourse-tutorial.patroni-postgresql-k8s/20261209-103530F
```

The Charmed PostgreSQL documentation has the options for each storage
provider, and the credentials to save for a later restore:

- {ref}`Configure S3 for AWS <postgresql:configure-s3-aws>`
- {ref}`Configure S3 for RadosGW <postgresql:configure-s3-radosgw>`
- {ref}`How to create a backup <postgresql:create-a-backup>`

## Restore the PostgreSQL database

To restore a backup into the deployment that created it, pass the `backup-id`
from the first column of the `list-backups` output:

```
juju run postgresql-k8s/leader restore backup-id=<BACKUP_ID>
```

The action starts the restore:

```{terminal}
:output-only:

restore-status: restore started
```

During the restore, `juju status` shows the PostgreSQL unit in the
`maintenance` status with the message `restoring backup`. The unit returns to
`active` when the restore is complete. In tests with a small database, the
restore took three to six minutes.

The Discourse unit stays `active` during the restore, but pages that read the
database return errors until the database is back. In tests, this took between
one and five minutes. Discourse then works again without a restart.

The restore returns the database to the state of the backup, so content that
was created after the backup is gone.

For the prerequisites of a restore, see
{ref}`How to restore a local backup <postgresql:restore-a-backup>`.
To restore the backup into a new deployment, see
{ref}`How to migrate a cluster <postgresql:migrate-a-cluster>`.

## Restore into a different S3 bucket

The S3 bucket contains all the uploaded files, and the database backup doesn't
include them. Back up the bucket too. How to do that depends on the storage
provider. For Amazon S3, see
[Amazon S3 backups](https://docs.aws.amazon.com/aws-backup/latest/devguide/s3-backups.html)
in the AWS Backup documentation. With any S3-compatible storage, you can copy
the bucket to a second bucket with a client such as
[`rclone sync`](https://rclone.org/commands/rclone_sync/). The tests for this
guide copied a bucket on a Ceph Object Gateway that way.

If the restored Discourse uses another bucket than the original one, extra steps
are needed. See
[Moving from one S3 bucket to another](https://meta.discourse.org/t/moving-from-one-s3-bucket-to-another/184779)
for the procedure. In short: copy the files to the new bucket, set `s3_bucket`
to the new bucket (see {ref}`how_to_configure_s3`), remap the domain name of
the bucket, and rebuild the posts.

Until the remap, the posts and the records of the uploaded files still point
to the old bucket. The domain name of a bucket is the host in the address of an
uploaded file. For example, in the address
`//uploads-b.s3.example.com/original/1X/<FILE>.png`, it is
`uploads-b.s3.example.com`.

Run the remap in the Discourse container:

```
juju ssh --container discourse discourse-k8s/0 pebble exec \
  --context=discourse --user=_daemon_ -w=/srv/discourse/app/ \
  -- /srv/discourse/app/bin/bundle exec script/discourse remap \
  --force <OLD_BUCKET_DOMAIN> <NEW_BUCKET_DOMAIN>
```

The `--force` option skips the confirmation that the command asks for before
it rewrites data. The command reports what it does, and in which tables it
changed rows. For example, after a move from the bucket `uploads-b` to the
bucket `uploads-c`:

```{terminal}
:output-only:

Rewriting all occurrences of uploads-b.s3.example.com to uploads-c.s3.example.com
WILL RUN ON 'default' DB

Remapping tables on default...

posts=1
uploads=1
Done
```

Then rebuild the posts:

```
juju ssh --container discourse discourse-k8s/0 pebble exec --context=discourse --user=_daemon_ -w=/srv/discourse/app/ -- bundle exec rake posts:rebake
```

The task ends by printing the number of posts that it rebuilt:

```{terminal}
:output-only:

Rebaking post markdown for 'default'
        8 / 8 (100.0%)
8 posts done!
```

The posts then point to the new bucket, and the uploaded files load from
there.
