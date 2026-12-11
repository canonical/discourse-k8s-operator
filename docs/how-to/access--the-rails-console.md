---
myst:
  html_meta:
    "description lang=en": "Learn how to access the Rails console to manage your Discourse charm deployment."
---

(how_to_access_the_rails_console)=

# How to access the Rails console

Manage Discourse through Juju where you can, for example with the charm's
{ref}`actions <reference_actions>`. For administrative tasks that Juju doesn't
cover, use the Rails console.

The console loads Discourse's production environment, so the code that you run
there acts on the live site's data. The upstream
[Administrative Bulk Operations](https://meta.discourse.org/t/administrative-bulk-operations/118349)
guide, which lists common console tasks, asks you to have a recent backup
before you work in the console. See {ref}`how_to_backup_and_restore`.

## Access the console

Switch to the Juju model that contains Discourse, if necessary:

```
juju switch <MODEL_NAME>
```

Open a shell in the Discourse container of the leader unit:

```
juju ssh --container discourse discourse-k8s/leader bash
```

Start the console with Pebble:

```
pebble exec --user=_daemon_ --context=discourse -w=/srv/discourse/app -ti -- /srv/discourse/app/bin/bundle exec rails console
```

The console is ready when it shows the `discourse(prod)` prompt:

```{terminal}
:output-only:

Loading production environment (Rails 8.1.4.1)
discourse(prod):001>
```

Enter Ruby code at the prompt. For example, show the Discourse version:

```
Discourse::VERSION::STRING
```

The console prints the result:

```{terminal}
:output-only:

=> "2026.7.7"
```

Enter `exit` to leave the console, and `exit` again to close the shell in the
container.

For the options of `pebble exec`, see the
[Pebble CLI reference](https://ubuntu.com/docs/pebble/reference/cli-commands/#reference-pebble-exec-command).

## Run a single command

To run Ruby code without opening the console, pass the code to `rails runner`.
Put the whole remote command in quotes, so that the Ruby code reaches the
container unchanged:

```
juju ssh --container discourse discourse-k8s/leader "pebble exec --user=_daemon_ --context=discourse -w=/srv/discourse/app -- /srv/discourse/app/bin/rails runner \"puts Discourse::VERSION::STRING\""
```

The command prints the result:

```{terminal}
:output-only:

2026.7.7
```

Without the outer quotes, the command prints an empty line instead of the
result.
