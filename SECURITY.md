# Running a private inspection

The API and annotation tools are designed for one operator on a trusted machine. They have no login. Keep the loopback bindings and do not forward these ports to the internet. Use the static replay when sharing a demonstration.

## What stays on disk

The API writes uploaded images, masks, traces and operator notes to `artifacts/inspections`. Blind annotations go to `data/annotations.json`. Both directories are ignored by Git. There is no automatic expiration. Remove records you no longer need according to your data retention rules.

Only load model files and calibration bundles from trusted sources. The registry checks that a model matches its recorded digest. This check depends on the integrity of the registry itself.

## Optional model provider

The default fixed policy runs without an API key. The hosted strategy sends detection scores, bounding boxes, region counts and areas to the configured HTTPS provider. Review the provider and its data terms before using it. Keep credentials outside tracked files. If a key leaks, revoke it at the provider before cleaning up the repository.

## Reporting problems

Use GitHub's private vulnerability reporting option when available. Otherwise, open an issue asking for a private contact channel. Keep inspection images, access tokens, logs and reproduction details out of public issues.
