(how_to_backup_and_restore)=

# How to back up and restore Discourse

There are two ways to back up and restore Discourse:

- Back up and restore the database with
  [Charmed PostgreSQL K8s](https://charmhub.io/postgresql-k8s) or
  [Charmed PostgreSQL](https://charmhub.io/postgresql).
- Use the backup feature of Discourse itself.

With PostgreSQL 16, which the {ref}`deployment tutorial <tutorial>` deploys,
use the first way. The backup feature of Discourse doesn't work there.

This guide assumes that S3 is configured (see {ref}`how_to_configure_s3`).
Running the Discourse charm without S3 is not recommended: it doesn't work with
more than one unit, and data can be lost when the workload container restarts.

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

backups: |-
  Storage bucket name: pg-backups
  Backups base path: /postgresql/backup/

  backup-id            | action              | status   | reference-backup-id  | LSN start/stop          | start-time           | finish-time          | timeline | backup-path
  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  2026-12-08T23:17:10Z | full backup         | finished | None                 | 0/6000028 / 0/60037F8   | 2026-12-08T23:17:10Z | 2026-12-08T23:17:39Z | 1        | /discourse-upgrade.patroni-postgresql-k8s/20261208-231710F
```

The Charmed PostgreSQL documentation has the options for each storage
provider, and the credentials to save for a later restore:

- [Configure S3 for AWS](https://canonical.com/data/postgresql/docs/16/how-to/back-up-and-restore/configure-s3-aws/)
- [Configure S3 for RadosGW](https://canonical.com/data/postgresql/docs/16/how-to/back-up-and-restore/configure-s3-radosgw/)
- [How to create a backup](https://canonical.com/data/postgresql/docs/16/how-to/back-up-and-restore/create-a-backup/)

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
`active` when the restore is complete. In a test with a small database, the
restore took about four and a half minutes, and the Discourse unit stayed
`active` throughout.

The restore returns the database to the state of the backup, so content that
was created after the backup is gone.

For the prerequisites of a restore, see
[How to restore a local backup](https://canonical.com/data/postgresql/docs/16/how-to/back-up-and-restore/restore-a-backup/).
To restore the backup into a new deployment, see
[How to migrate a cluster](https://canonical.com/data/postgresql/docs/16/how-to/back-up-and-restore/migrate-a-cluster/).

## Back up with the Discourse backup feature

````{warning}
The backup feature of Discourse doesn't work when Discourse uses PostgreSQL 16.
The Discourse image contains the PostgreSQL 14 client, which refuses to dump a
newer server, so the backup fails with these messages:

```
pg_dump: error: server version: 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1); pg_dump version: 14.24 (Ubuntu 14.24-0ubuntu0.22.04.1)
pg_dump: error: aborting because of server version mismatch
```

A backup that is started from the web interface fails in the same way, and
Discourse sends the administrator a "Backup failed" message. Restoring a
Discourse backup archive into this deployment fails too.
````

A site administrator can create a backup from the web interface. See
[Create, download, and restore a backup of your Discourse database](https://meta.discourse.org/t/create-download-and-restore-a-backup-of-your-discourse-database/122710/1)
for the full process. Discourse can also create backups on a schedule. See
[Configure automatic backups for Discourse](https://meta.discourse.org/t/configure-automatic-backups-for-discourse/14855/1).

If `s3_backup_bucket` is set, Discourse stores the backups in that bucket (see
{ref}`how_to_configure_s3`). Otherwise, Discourse stores them in one of the
workload containers, in `/srv/discourse/app/public/backups/default/`. Backups in
a container don't work correctly with more than one unit, and you need to copy
them to a safer place. Copy a backup with the Discourse admin interface or with
{ref}`juju scp <juju:command-juju-scp>`:

```
juju scp --container discourse discourse-k8s/0:/srv/discourse/app/public/backups/default/<FILE> ./<FILE>
```

Give the destination a file name. With `.` as the destination, the command
fails with `ERROR open .: is a directory`.

## Restore into a different S3 bucket

The S3 bucket contains all the uploaded files. Back up the bucket too. This
guide doesn't explain how.

If the restored Discourse uses another bucket than the original one, extra steps
are needed. See
[Moving from one S3 bucket to another](https://meta.discourse.org/t/moving-from-one-s3-bucket-to-another/184779)
for the procedure. It ends with a remap of the bucket's domain name and a
rebuild of the posts.

Run the remap in the Discourse container:

```
juju ssh --container discourse discourse-k8s/0 pebble exec --context=discourse --user=_daemon_ -w=/srv/discourse/app/ -- /srv/discourse/app/bin/bundle exec script/discourse remap --force <OLD_BUCKET_DOMAIN> <NEW_BUCKET_DOMAIN>
```

The `--force` option skips the confirmation that the command asks for before
it rewrites data. The command reports what it does:

```{terminal}
:output-only:

Rewriting all occurrences of old-bucket.example.com to new-bucket.example.com
WILL RUN ON 'default' DB

Remapping tables on default...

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
        9 / 9 (100.0%)
9 posts done!
```
