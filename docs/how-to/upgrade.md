---
myst:
  html_meta:
    "description lang=en": "Learn how to upgrade the Discourse charm."
---

(how_to_upgrade)=

# How to upgrade

Upgrade the Discourse charm with `juju refresh`. A refresh replaces the charm
and the Discourse image, and each unit applies the database schema changes of
the new Discourse version before it serves requests again.

Plan for a short outage, even if the application has several units. Kubernetes
replaces the pods in quick succession, without waiting for the first replaced
unit to serve requests again. In tests with two units, no unit served requests
for 30 to 50 seconds, and both units served requests again less than two
minutes after the refresh started.

## Back up the database

An upgrade can change the database schema, so back up the database first. See
{ref}`how_to_backup_and_restore`.

## Refresh the charm

Check the revision and the channel that the application runs:

```
juju status discourse-k8s
```

The `Rev` and `Channel` columns show them:

```{terminal}
:output-only:
:scroll:

Model              Controller          Cloud/Region        Version  SLA          Timestamp
discourse-upgrade  concierge-microk8s  microk8s/localhost  3.6.30   unsupported  13:15:13Z

App            Version   Status  Scale  Charm          Channel        Rev  Address        Exposed  Message
discourse-k8s  2026.7.3  active      2  discourse-k8s  latest/stable  326  10.152.183.47  no

Unit              Workload  Agent  Address       Ports  Message
discourse-k8s/0*  active    idle   10.1.154.248
discourse-k8s/1   active    idle   10.1.154.251
```

Refresh the charm to the latest revision in its channel:

```
juju refresh discourse-k8s
```

If the application already runs that revision, Juju reports that there is
nothing to do:

```{terminal}
:output-only:

charm "discourse-k8s": already up-to-date
```

To move to another channel, name the channel:

```
juju refresh discourse-k8s --channel <CHANNEL>
```

For example, a refresh from `latest/stable` to `latest/edge` prints something
similar to:

```{terminal}
:output-only:

Added charm-hub charm "discourse-k8s", revision 333 in channel latest/edge, to the model
no change to endpoints in space "alpha": database, grafana-dashboard, logging, metrics-endpoint, nginx-route, oauth, redis, restart, saml, valkey
```

For the other options of the command, see {ref}`juju refresh <juju:command-juju-refresh>`.

## Verify the upgrade

While the upgrade runs, `juju status` shows each unit with messages such as
`stopping charm software`, `Awaiting restart operation`, and
`Executing migrations`.

The upgrade is complete when all the units are `active` again. Run
`juju status` to check that the application shows the new revision and the new
Discourse version:

```{terminal}
:output-only:
:scroll:

Model              Controller          Cloud/Region        Version  SLA          Timestamp
discourse-upgrade  concierge-microk8s  microk8s/localhost  3.6.30   unsupported  13:17:26Z

App             Version   Status  Scale  Charm           Channel      Rev  Address         Exposed  Message
discourse-k8s   2026.7.7  active      2  discourse-k8s   latest/edge  333  10.152.183.47   no
postgresql-k8s  16.15     active      1  postgresql-k8s  16/stable    957  10.152.183.164  no
redis-k8s       7.2.5     active      1  redis-k8s       latest/edge   42  10.152.183.144  no

Unit               Workload  Agent  Address       Ports  Message
discourse-k8s/0*   active    idle   10.1.154.253
discourse-k8s/1    active    idle   10.1.154.252
postgresql-k8s/0*  active    idle   10.1.154.247         Primary
redis-k8s/0*       active    idle   10.1.154.250
```

If the deployment uses Redis and you want to move it to Valkey, continue with
the `valkey` section of {ref}`reference_integrations`, which describes the
switch.

## Migrate from the pod-spec charm

Revision 6 of the charm is the last pod-spec revision: Juju runs Discourse in a
Kubernetes Deployment. Later revisions are sidecar charms, which run Discourse
in a StatefulSet. During the migration, Juju deletes the Deployment and its
ingress and creates the StatefulSet from scratch, so Discourse is unavailable
from the moment you stop the application until the ingress exists again.

Migrate to revision 28 of the charm, which deploys Discourse 2.8.14. It is the
last revision with the `db` endpoint that the PostgreSQL charm of a pod-spec
deployment provides. Juju refuses a refresh to a later revision:

```{terminal}
:output-only:

ERROR cannot upgrade application "discourse-k8s" to charm "ch:amd64/focal/discourse-k8s-249": would break relation "discourse-k8s:db postgresql-k8s:db"
```

Later revisions use the `database` endpoint. To go past revision 28, you also
have to move the data to a PostgreSQL charm that provides this endpoint. This
guide doesn't cover that move, and it was not tested with Discourse. The
Charmed PostgreSQL documentation describes it in two guides:

- {ref}`Migrate data via pg_dump <postgresql-14:migrate-data-via-pg-dump>`,
  from the legacy charm to the `14/stable` track.
- {ref}`How to migrate data from PostgreSQL 14 to 16 <postgresql:migrate-data-from-14-to-16>`.
  Current revisions of the Discourse charm require PostgreSQL 15 or later (see
  {ref}`reference_integrations`).

The steps were tested with Juju 2.9.61, from revision 6 of the charm with
revision 20 of the `postgresql-k8s` charm. The commands are those of Juju 2.9,
which has no `juju integrate` command: this section uses `juju relate` instead.

### Check the configuration

Revision 28 doesn't have the following configuration options of the pod-spec
charm:

* `db_name`: The sidecar charm only uses a database with the name `discourse`.
  See {ref}`how_to_upgrade_rename_database`.
* `redis_host`: Redis must be a charm that is integrated with Discourse. See
  {ref}`how_to_upgrade_redis_charm`.
* `tls_secret_name`: The Nginx Ingress Integrator charm takes the name of the
  secret. See {ref}`how_to_upgrade_add_ingress`.
* `discourse_image`, `image_user`, and `image_pass`: The image is a resource of
  the charm.
* `max_body_size`.

(how_to_upgrade_redis_charm)=

### Deploy Redis as a charm

Skip this step if Redis is already a charm that is integrated with Discourse.

If the pod-spec deployment uses `redis_host` to connect to a Redis server,
deploy the Redis charm before the migration:

```
juju deploy redis-k8s --channel latest/edge
```

Wait until `juju status` shows the `redis-k8s` unit as `active`. Then integrate
it with Discourse:

```
juju relate discourse-k8s redis-k8s
```

Juju replaces the Discourse pod, and Discourse connects to the Redis charm
instead of the server that `redis_host` names. Wait until the `discourse-k8s`
unit is `active` again. In a test, this took three minutes.

Don't leave this step for later. If you add the relation after the refresh, the
`redis-relation-changed` hook of the Discourse unit fails, and it fails again
each time Juju retries it.

### Stop the application

Back up the database first. For example, write a dump from the PostgreSQL pod
to a file:

```
kubectl exec -n <MODEL_NAME> postgresql-k8s-0 -c postgresql-k8s -- pg_dump -U postgres -Fc discourse-k8s > discourse-k8s.dump
```

Juju refuses to refresh a pod-spec charm to a sidecar charm while the
application has units. Remove the units:

```
juju scale-application discourse-k8s 0
```

Wait until `juju status discourse-k8s` no longer lists a unit. The Discourse pod
needs up to half a minute longer to stop. Check that it is gone:

```
kubectl get pods -n <MODEL_NAME>
```

The list must not contain a `discourse-k8s` pod other than
`discourse-k8s-operator-0`.

(how_to_upgrade_rename_database)=

### Rename the database

The pod-spec charm keeps its data in a database that has the name of the
application, `discourse-k8s`, unless `db_name` sets another name. The sidecar
charm only uses a database with the name `discourse`. If there is none, the
charm gets a new, empty database, and the forum starts without its content.

Rename the database in the PostgreSQL pod:

```
kubectl exec -n <MODEL_NAME> postgresql-k8s-0 -c postgresql-k8s -- psql -U postgres -c 'ALTER DATABASE "discourse-k8s" RENAME TO discourse'
```

The command prints `ALTER DATABASE`. If it fails with the error
`database "discourse-k8s" is being accessed by other users`, the Discourse pod
is still stopping. Run the command again.

### Refresh the charm

With `--revision`, Juju 2.9 attaches the newest Discourse image to the charm.
Revision 28 can't start that image, and the unit fails with the error
`unknown user discourse`. Download the reference to the image that was released
with revision 28:

```
curl -sL -o discourse-image.json https://api.charmhub.io/api/v1/resources/download/charm_40GyibqDE9fwtHzhbCfYzIIdbmSKSJQJ.discourse-image_21
```

The file contains the location of the image and a token to download it.
Refresh the charm with this image, and add a unit again:

```
juju refresh discourse-k8s --revision 28 --resource discourse-image=./discourse-image.json
juju scale-application discourse-k8s 1
```

The unit downloads the image, applies the database schema changes, and compiles
the assets. In tests, with the image already on the node, the unit was `active`
two minutes after the second command. Run `juju status` to follow it. The data
is migrated when the unit is `active` and the application shows Discourse
2.8.14:

```{terminal}
:output-only:
:scroll:

Model     Controller  Cloud/Region        Version  SLA          Timestamp
podspec5  podspec29   microk8s/localhost  2.9.61   unsupported  20:27:08-05:00

App             Version                       Status  Scale  Charm           Channel        Rev  Address         Exposed  Message
discourse-k8s   2.8.14                        active      1  discourse-k8s   latest/stable   28  10.152.183.161  no
postgresql-k8s  res:postgresql-image@8a72e11  active      1  postgresql-k8s  latest/stable   20  10.152.183.60   no       Pod configured
redis-k8s       7.2.5                         active      1  redis-k8s       latest/edge     42  10.152.183.167  no

Unit               Workload  Agent  Address      Ports     Message
discourse-k8s/0*   active    idle   10.1.231.77
postgresql-k8s/0*  active    idle   10.1.231.74  5432/TCP  Pod configured
redis-k8s/0*       active    idle   10.1.231.78
```

After the migration, PostgreSQL has a `discourse-k8s` database again. It is
empty, and Discourse doesn't use it.

(how_to_upgrade_add_ingress)=

### Add the ingress

A sidecar charm doesn't create the ingress. Deploy the
[Nginx Ingress Integrator charm](https://charmhub.io/nginx-ingress-integrator)
and integrate it with Discourse:

```
juju deploy nginx-ingress-integrator
juju relate nginx-ingress-integrator discourse-k8s
```

If you require TLS, set the name of the Kubernetes secret that holds the certificate:

```
juju config nginx-ingress-integrator tls-secret-name=<TLS_SECRET_NAME>
```

If your cluster has RBAC, give the charm access to the cluster:

```
juju trust nginx-ingress-integrator --scope cluster
```

Discourse answers on its hostname again when `juju status` shows the
`nginx-ingress-integrator` unit as `active`.
