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

For example, a refresh from `latest/stable` to `latest/edge` prints:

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

It is recommended to take a database backup before starting an upgrade from pod-spec to the sidecar version of the discourse-k8s charm.

When upgrading from the pod-spec charm some downtime is to be expected. The existing Deployment will be deleted and a new StatefulSet will be created from scratch. Hence, the charm will be unresponsive while the discourse image resource is downloaded from the Charmhub registry and the first unit is spun up.

The [Nginx Ingress Integrator charm](https://charmhub.io/nginx-ingress-integrator) should now be deployed alongside the Discourse charm and related and configured appropriately to provision the ingress resources as they are not provided by sidecar charms. After upgrading to the sidecar version, deploy and relate it:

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

Because the pod-spec charm doesn't [store state](https://discourse.charmhub.io/t/keeping-state-in-juju-controllers-in-operator-framework/3303) in the Juju controller, during the upgrade the charm stored state will be lost, so the database relations will have to be recreated in order to exchange the connection details again. First remove the relations:

```
juju remove-relation redis-k8s:redis discourse-k8s:redis
juju remove-relation postgresql-k8s discourse-k8s
```

Wait until `juju status --relations` no longer lists the two relations. If you add them again before that, Juju refuses with the error `relation ... is dying, but not yet removed`. Then add the relations again:

```
juju relate redis-k8s:redis discourse-k8s:redis
juju relate postgresql-k8s discourse-k8s
```

Note also that the following configuration options have been dropped, so manual intervention to prepare for the upgrade might be needed.

* `db_name`: Customizing the name of the database Discourse connects to is not supported anymore. The database will have to be renamed to `discourse`, in order for the charm to be able to connect to it.
* `redis_host`: Using a Redis instance not provided by a charm is not supported anymore. Redis should now be deployed as a charm and related to Discourse. The charm will automatically retrieve all the settings needed to connect to it from the relation. You can do this as follows:

```
juju deploy redis-k8s --channel latest/edge
juju relate discourse-k8s redis-k8s
```

* `tls_secret_name`: Providing the TLS secret with the charm configuration is not supported anymore. The secret must be provided now using the [Nginx Ingress Integrator charm](https://charmhub.io/nginx-ingress-integrator) using the `tls-secret-name` option. See above for an example.

Given that the image is now packed and released as a charm resource, the following configuration options have been dropped too:

* `discourse_image`
* `image_user`
* `image_pass`

<!-- TODO: Replace with intersphinx ref - could not find target for attach-resource CLI command -->
You can use a different image than the one deployed by default with the charm using the [attach-resource](https://documentation.ubuntu.com/juju/3.6/reference/juju-cli/list-of-juju-cli-commands/attach-resource/) Juju command.