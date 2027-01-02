# Releasing Quiet Llama components

Each component has its own version and tag prefix. Choose a tag that runs only the intended workflow.

| Component | New release tag | First monorepo release |
| --- | --- | --- |
| `headlamp/node-overview` | `headlamp-node-overview-vX.Y.Z` | [v0.2.1](https://github.com/karma-git/quiet-llama/releases/tag/headlamp-node-overview-v0.2.1) |
| `headlamp/traefik` | `headlamp-traefik-plugin-vX.Y.Z` | [v0.1.1](https://github.com/karma-git/quiet-llama/releases/tag/headlamp-traefik-plugin-v0.1.1) |
| `charts/app` | `helm-app-vX.Y.Z` | Pending |
| `charts/extra` | `helm-extra-vX.Y.Z` | [0.1.2](https://github.com/karma-git/quiet-llama/tree/helm-extra-v0.1.2/charts/extra) |
| `bb/nexus` | `nexus/vX.Y.Z` | Pending |
| `bb/nexus-usage` | `nexus-usage/vX.Y.Z` | Pending |

## BB

Each plugin has its own `package.json` and lockfile. Run `npm version X.Y.Z --no-git-tag-version` in the plugin directory and include both files in the PR. After merge, tag the verified commit with `nexus/vX.Y.Z` or `nexus-usage/vX.Y.Z`. To install from Git, pass the plugin name with `--plugin` and specify the full tag or branch after `@`. The collection index is in `.bb/plugins.json`.

## Headlamp

1. Run `npm version X.Y.Z --no-git-tag-version` from `headlamp/traefik`. For Node Overview run it from `headlamp/node-overview` with `-w headlamp-node-overview`. Include the manifest and lockfile in a pull request.
2. After merge publish a [GitHub Release](https://github.com/karma-git/quiet-llama/releases) with the component tag on the tested commit. The workflow attaches a `.tar.gz` archive. Find its SHA-256 in the packaging log.
3. Update the version, date, archive URL and checksum in `artifacthub-pkg.yml` in a separate PR. For the first release also update the download links in the plugin README. Keep existing links until the replacement archive is available.

The existing Artifact Hub registrations should point to the `headlamp/node-overview` and `headlamp/traefik` directories on `main`, retaining the original `repositoryID` values. Verify indexing and installation in Headlamp for both entries.

## Helm App

Update the version in [Chart.yaml](charts/app/Chart.yaml) and tag the release with `helm-app-vX.Y.Z`. The workflow runs `helm lint`, the contract test suite, `kubeconform` manifest validation, and publishes to `oci://ghcr.io/karma-git/charts/app` using `GITHUB_TOKEN`. Check that the GHCR package is public and grants `quiet-llama` write access under Manage Actions access, then test `helm pull` without authentication after publication.

## Helm Extra

Update the version in [Chart.yaml](charts/extra/Chart.yaml) and tag the release. The workflow publishes to `oci://ghcr.io/karma-git/charts/extra` using `GITHUB_TOKEN`. Check that the GHCR package is public and grants `quiet-llama` write access under Manage Actions access. Test `helm pull` without authentication after publication. Docker Hub carries the versions before `0.1.2`.

## Release history

The last standalone versions were Node Overview 0.2.0, Traefik 0.1.0 and Helm Extra 0.1.1. Use the table above to find the first monorepo releases. Verify both plugin downloads and the chart after a change to the publishing configuration.
