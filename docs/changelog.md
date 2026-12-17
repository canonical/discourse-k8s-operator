(changelog)=

# Changelog

## 2026-12-15

- docs: Add the how-to guide "Secure your deployment": TLS at the ingress, SMTP
  encryption, request limits, CORS, the web application firewall, access
  control, updates, monitoring, and backups.
- chore: Update ImageMagick to 7.1.2-38 in the Discourse rock.

## 2026-12-11

- docs: Apply review comments to the tutorial and the how-to guides: add page
  descriptions, split long commands over several lines, link the PostgreSQL
  documentation through intersphinx, and add links for backing up an S3 bucket and
  for moving the data off the legacy PostgreSQL charm.
- chore: Update ImageMagick to 7.1.2-36 in the Discourse rock.

## 2026-12-10

- docs: Add what a second test round showed to the SMTP, SAML, and backup guides:
  the output of a successful test email, what `smtp_domain` and STARTTLS do, how the
  first sign-in and the group sync behave, and a bucket move from start to finish.
- docs: Rewrite the pod-spec migration section of the upgrade guide after testing it on
  Juju 2.9: the target revision, the scale-down, the database rename, the image to
  attach, and when to add the Redis charm.

## 2026-12-09

- Set the unit to blocked status when related to PostgreSQL lower than 15, which
  Discourse no longer supports, instead of retrying the failing database migration.
- docs: Update the how-to guides after running each of them end to end: correct the
  steps that failed, and add commands, expected output, and links to upstream
  documentation.
- docs: Fix the ingress command, the RBAC check, and the Multipass steps in the tutorial.

## 2026-12-04

- Prefer the `valkey` relation over the `redis` relation when both are related, instead of
  blocking. Discourse keeps using Redis until Valkey provides valid connection details.

## 2026-12-03

- Fix the lp1903695.patch rock patch so it applies to Discourse v2026.7.7
- Build libvips 8.18.7 in the Discourse rock, required by Discourse v2026.7.7
  for image processing

## 2026-11-19

- Upgrade Ruby in the Discourse rock from 3.4.7 to 3.4.13 to fix the Regexp and
  String case conversion remote code execution vulnerabilities announced on
  2026-11-18.

## 2026-11-05

- Add `valkey` relation, which can be used instead of the `redis` relation.

## 2026-10-16

- Update Markdown plugin, fixing deprecation warning of .es6 file extension.

## 2026-10-12

- test: Run the unit tests with warnings promoted to errors, so deprecations
  and resource leaks fail the suite instead of scrolling past in the log.

## 2026-09-30

- docs: Updated the home page to implement the new pattern.

## 2026-09-25

- Fix Discourse database and backup connections when the database relation uses a non-default port.

## 2026-09-24

- chore(docs): Manually update the documentation files, and add a new
  workflow to automatically manage updates.

## 2026-08-24

- feat(docs): onboard repository into Copier-based central management solution
  in canonical/platform-engineering-documentation-files.

## 2026-04-24

- docs: Add and update landing pages for how-to and reference sections.

## 2026-01-08

- Add `oauth` relation, which provides necessary config to the charm to operate OIDC for Discourse.

## 2025-01-06

- docs: Fixed errors raised by Vale.
- Change Discourse to use new tag versioning.

## 2025-12-17

- Moved "Charm architecture" document from Explanation to Reference category.

## 2025-11-19

- docs: Update requirements section of the tutorial based on UX research.

## 2025-10-03

- Add Discourse Signatures plugin to the rock.

## 2025-09-24

- docs: Add how-to landing page to Contents section.
- chore: Remove src-docs and update PR template.

## 2025-09-22

- docs: Update tutorial based on user feedback.

## 2025-09-18

- docs: Add security documentation.

## 2025-06-26

- docs: Fix broken links in the tutorial.

## 2025-06-23

- Add Discourse Service Health Grafana dashboard.

## 2025-04-09

- Add how-to landing page.

## 2025-02-26

- Add charm architecture diagram.

## 2025-01-20

- Add changelog for tracking user-relevant changes.

## 2024-12-09

- Add `sidekiq_max_memory` config option to control `UNICORN_SIDEKIQ_MAX_RSS` environment variable.

## 2024-11-26

- Removed broken [Discourse Rad plugin](https://github.com/canonical/discourse-rad-plugin.git).
- Update Ruby version to 3.2.6
