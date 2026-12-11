---
myst:
  html_meta:
    "description lang=en": "Walk through each step of the process to achieve a basic Discourse deployment."
---

(tutorial)=

# Deploy the Discourse charm for the first time

In this tutorial, we'll go through each step of the process to get a basic Discourse deployment.

## What you'll need

You will need a working station, e.g., a laptop, with AMD64 architecture. Your working station
should have at least 4 CPU cores, 8 GB of RAM, and 50 GB of disk space.

````{tip}
You can use Multipass to create an isolated environment by running:
```
multipass launch 24.04 --name charm-tutorial-vm --cpus 4 --memory 8G --disk 50G
```
Then open a shell in the instance, and run all the commands of this tutorial there:
```
multipass shell charm-tutorial-vm
```
When using a Multipass VM, make sure to replace `127.0.0.1` IP addresses with the
VM IP in steps that you run on your own machine, such as opening Discourse in a
browser. To get the IP address of the Multipass instance run
`multipass info charm-tutorial-vm`.
````

This tutorial requires the following software to be installed on your working station
(either locally or in the Multipass VM):

- Juju 3.6
- MicroK8s 1.36

Use [Concierge](https://github.com/canonical/concierge) to set up Juju and MicroK8s:

```
sudo snap install --classic concierge
sudo concierge prepare -p microk8s
```

This first command installs Concierge, and the second command uses Concierge to install
and configure Juju and MicroK8s.

MicroK8s must have an ingress controller enabled. Complete this requirement by running:

```
sudo microk8s enable ingress
```

For more details, see [Add-on: Ingress](https://microk8s.io/docs/addon-ingress).

For this tutorial, Juju must be bootstrapped to a MicroK8s controller. Concierge should
complete this step for you, and you can verify by checking for `msg="Bootstrapped Juju" provider=microk8s`
in the terminal output and by running `juju controllers`.

If Concierge did not perform the bootstrap, run:

```
juju bootstrap microk8s tutorial-controller
```

## What you'll do

1. Deploy the Discourse charm
2. Integrate with `nginx-ingress-integrator`, `postgresql-k8s` and `valkey` charms
3. Inspect the Kubernetes resources created
4. Create an admin user and log in
5. Clean up the environment

### Add a Juju model for the tutorial

To easily clean up the resources and separate your workload from the contents of this tutorial, set up a new Juju model named `discourse-tutorial`:

```
juju add-model discourse-tutorial
```

### Deploy the charms

Discourse requires connections to PostgreSQL and Valkey. For more information, see the {ref}`Charm Integrations <reference_integrations>`.

```{note}
Discourse requires PostgreSQL 15 or later, with extensions available in the relation.
Valkey support requires the Discourse charm from `latest/edge`. Use Valkey's
`9/edge` channel, which provides the client permissions required by Discourse.
```

Deploy the charms:

```
juju deploy valkey --channel 9/edge --trust
juju deploy postgresql-k8s --channel 16/stable --trust
juju deploy discourse-k8s --channel latest/edge
```

Enable the required PostgreSQL extensions (for `16/stable`, use kebab-case option names):

```
juju config postgresql-k8s plugin-hstore-enable=true plugin-pg-trgm-enable=true plugin-vector-enable=true
```

### Integrate with the Valkey charm and the PostgreSQL k8s charm

Integrate `valkey` and `postgresql-k8s` to `discourse-k8s`:

```
juju integrate discourse-k8s valkey
juju integrate discourse-k8s postgresql-k8s
```

By running `juju status --relations` the current state of the deployment can be queried.
The output should look similar to the following:

```{terminal}
:output-only:
:scroll:

Model               Controller          Cloud/Region        Version  SLA          Timestamp
discourse-tutorial  concierge-microk8s  microk8s/localhost  3.6.30   unsupported  09:53:25Z

App             Version   Status  Scale  Charm           Channel      Rev  Address         Exposed  Message
discourse-k8s   2026.7.7  active      1  discourse-k8s   latest/edge  333  10.152.183.81   no
postgresql-k8s  16.15     active      1  postgresql-k8s  16/stable    957  10.152.183.186  no
valkey          9.0.4     active      1  valkey          9/edge       180  10.152.183.161  no

Unit               Workload  Agent  Address       Ports  Message
discourse-k8s/0*   active    idle   10.1.154.218
postgresql-k8s/0*  active    idle   10.1.154.217         Primary
valkey/0*          active    idle   10.1.154.209

Integration provider            Requirer                        Interface          Type     Message
discourse-k8s:restart           discourse-k8s:restart           rolling_op         peer
postgresql-k8s:database         discourse-k8s:database          postgresql_client  regular
postgresql-k8s:database-peers   postgresql-k8s:database-peers   postgresql_peers   peer
postgresql-k8s:refresh-v-three  postgresql-k8s:refresh-v-three  refresh            peer
postgresql-k8s:restart          postgresql-k8s:restart          rolling_op         peer
valkey:refresh-v-three          valkey:refresh-v-three          refresh            peer
valkey:rollingops-peers         valkey:rollingops-peers         rollingops-peers   peer
valkey:status-peers             valkey:status-peers             status_peers       peer
valkey:valkey-client            discourse-k8s:valkey            valkey_client      regular
valkey:valkey-peers             valkey:valkey-peers             valkey_peers       peer
```

The deployment finishes when all the charms show `Active` states.

Run `kubectl get pods -n discourse-tutorial` to see the pods that are being created by the charms:

```{terminal}
:output-only:

NAME                             READY   STATUS    RESTARTS   AGE
discourse-k8s-0                  2/2     Running   0          27m
modeloperator-689589b56b-8znhp   1/1     Running   0          29m
postgresql-k8s-0                 2/2     Running   0          28m
valkey-0                         2/2     Running   0          28m
```

### Provide ingress capabilities

In order to expose the charm, the Nginx Ingress Integrator needs to be deployed and integrated with Discourse:

```
juju deploy nginx-ingress-integrator
```

To check if RBAC is enabled run the following command:

```
sudo microk8s status --addon rbac
```

If it is enabled, then the output should be like the following:

```{terminal}
:output-only:

enabled
```

If the output is `disabled` then RBAC is not enabled.

If your cluster has RBAC enabled, you'll be prompted to run the following command:

```
juju trust nginx-ingress-integrator --scope=cluster
```

Then you need to integrate the charm with Nginx Ingress Integrator:

```
juju integrate discourse-k8s nginx-ingress-integrator
```

### Validate workload is reachable

To validate that you can successfully reach the deployed workload, run the following command:

```
curl http://discourse-k8s --resolve discourse-k8s:80:127.0.0.1
```

The command prints the HTML of the Discourse setup page.

### Create an admin user and log in

To create an admin user, use the `create-user` action:

```
juju run discourse-k8s/0 create-user admin=true email=email@example.com
```

The command will return the password of the created user. Discourse will be deployed with `discourse-k8s` as default hostname.

If you are following the tutorial in your local machine, modify your `/etc/hosts` file so that it points to `127.0.0.1`:

```
echo "127.0.0.1 discourse-k8s" | sudo tee -a /etc/hosts
```

In a Multipass instance, the line is lost when the instance restarts, because
cloud-init rewrites `/etc/hosts` at each start. Add the line again after a
restart.

After that, visit `http://discourse-k8s` to reach Discourse, using the credentials returned from the `create-user` action to login.

### Clean up the environment

Congratulations! You have successfully finished the Discourse tutorial. You can now remove the
model environment that you've created using the following command:

```
juju destroy-model discourse-tutorial --destroy-storage
```

If you used Multipass, to remove the Multipass instance you created for this tutorial, use the following command.

```
multipass delete --purge charm-tutorial-vm
```

Finally, remove the `127.0.0.1 discourse-k8s` line from the `/etc/hosts` file.

## Next steps

You achieved a basic deployment of the Discourse charm. If you want to go further in your deployment
or learn more about the charm, check out these pages:

- Perform basic operations with your deployment like
  {ref}`configuring S3 <how_to_configure_s3>`
  or {ref}`SMTP <how_to_configure_smtp>`.
- Make your deployment more secure by {ref}`configuring SAML <how_to_configure_saml>`,
  and learn more about the charm's security in
  {ref}`Security overview <explanation_security>`.
- Learn more about the available {ref}`relation endpoints <reference_integrations>`
  for the Discourse charm.
