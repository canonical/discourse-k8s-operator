(how_to_configure_hostname)=

# How to configure the hostname

This guide provides instructions for configuring the external hostname of the Discourse charm.

## Prerequisites

Have a Discourse deployment from `latest/edge`, integrated with PostgreSQL and
Valkey, as described in the {ref}`deployment tutorial <tutorial>`.

## Integrate with NGINX Ingress Integrator

Deploy the [nginx-ingress-integrator](https://charmhub.io/nginx-ingress-integrator) charm:

```
juju deploy nginx-ingress-integrator
```

If RBAC is enabled in your cluster, give the charm access to the cluster:

```
juju trust nginx-ingress-integrator --scope cluster
```

Integrate the charm with Discourse:

```
juju integrate discourse-k8s nginx-ingress-integrator
```

## Configure the hostname

The `external_hostname` configuration option sets the hostname that Discourse
and its ingress respond to. Set the option to your hostname:

```
juju config discourse-k8s external_hostname=<HOSTNAME>
```

## Verify the hostname

Run `juju status`. The output should look similar to the following:

```{terminal}
:output-only:

Model               Controller          Cloud/Region        Version  SLA          Timestamp
discourse-tutorial  concierge-microk8s  microk8s/localhost  3.6.30   unsupported  22:43:33Z

App                       Version   Status  Scale  Charm                     Channel        Rev  Address         Exposed  Message
discourse-k8s             2026.7.7  active      1  discourse-k8s             latest/edge    333  10.152.183.231  no
nginx-ingress-integrator  24.2.0    active      1  nginx-ingress-integrator  latest/stable  203  10.152.183.32   no       Ingress IP(s): 10.64.140.43
postgresql-k8s            16.15     active      1  postgresql-k8s            16/stable      957  10.152.183.239  no
valkey                    9.0.4     active      1  valkey                    9/edge         180  10.152.183.188  no

Unit                         Workload  Agent  Address      Ports  Message
discourse-k8s/0*             active    idle   10.1.160.81
nginx-ingress-integrator/0*  active    idle   10.1.160.96         Ingress IP(s): 10.64.140.43
postgresql-k8s/0*            active    idle   10.1.160.86         Primary
valkey/0*                    active    idle   10.1.160.80
```

Note the address after `Ingress IP(s):` in the message of the
`nginx-ingress-integrator` application.

Send a request to that address, with your hostname in the `Host` header:

```
curl -H "Host: <HOSTNAME>" http://<INGRESS_IP>/srv/status
```

When the ingress routes the hostname to Discourse, the response is:

```{terminal}
:output-only:

ok
```

Discourse restarts to apply the new hostname. For about half a minute after the
change, the request can return a `503` error, even though `juju status` already
shows `active`. If you get that error, send the request again.

To see the hostname in the ingress resource, list the ingresses in the model's
namespace:

```
kubectl get ingress -n <MODEL_NAME>
```

The `HOSTS` column shows the hostname:

```{terminal}
:output-only:

NAME                                        CLASS    HOSTS                   ADDRESS        PORTS   AGE
relation-11-discourse-example-com-ingress   public   discourse.example.com   10.64.140.43   80      5s
```

## Update links in existing posts

Skip this section for a site without content. According to the upstream
[Change the domain name or rename your Discourse](https://meta.discourse.org/t/change-the-domain-name-or-rename-your-discourse/16098)
guide, existing posts still refer to the old hostname after the change. The
guide replaces the old hostname with a remap and then rebuilds the posts.

The remap replaces every occurrence of the old hostname in all tables, so
{ref}`back up the database <how_to_backup_and_restore>` first. Then run the remap
in the Discourse container:

```
juju ssh --container discourse discourse-k8s/0 pebble exec --context=discourse --user=_daemon_ -w=/srv/discourse/app/ -- /srv/discourse/app/bin/bundle exec script/discourse remap --force <OLD_HOSTNAME> <HOSTNAME>
```

The `--force` option skips the confirmation that the command asks for before
it rewrites data. The command prints `Done` when it finishes.

Rebuild the posts:

```
juju ssh --container discourse discourse-k8s/0 pebble exec --context=discourse --user=_daemon_ -w=/srv/discourse/app/ -- bundle exec rake posts:rebake
```

The task ends by printing the number of posts that it rebuilt, for example
`9 posts done!`.
