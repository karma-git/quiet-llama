# Testing Helm App

The [app chart](../../charts/app/Chart.yaml) validates values strictly against [values.schema.json](../../charts/app/values.schema.json) (`additionalProperties: false` on fixed objects) and requires `image.repository` plus at least one of `image.tag` or `image.digest`. Shared pod and container helpers live in [templates/_pod.tpl](../../charts/app/templates/_pod.tpl) and [templates/_helpers.tpl](../../charts/app/templates/_helpers.tpl).

## Run local checks without a cluster

Run Helm lint (supplying placeholder image coordinates), the contract and negative-schema test suite in [test_app.py](../../tests/charts/test_app.py), `kubeconform` schema validation (if installed), and chart packaging.

```sh
helm lint ./charts/app --set image.repository=ghcr.io/karma-git/example,image.tag=v0.0.1
python3 -B -m unittest discover -s tests/charts -p 'test_app.py' -v
helm template demo ./charts/app --set image.repository=ghcr.io/example-org/demo,image.tag=v1.0.0 \
  | kubeconform -strict -ignore-missing-schemas -summary
helm package ./charts/app --destination "$(mktemp -d)"
```

To inspect rendered manifests for a custom values file without `kubeconform`, run:

```sh
helm template demo ./charts/app --set image.repository=ghcr.io/example-org/demo,image.tag=v1.0.0
```

[CI](../../.github/workflows/helm-app.yml) runs `helm lint`, the Python render and schema test suite, `kubeconform -strict -ignore-missing-schemas` across default/full/batch/non-Go scenarios, and `helm package` on every pull request touching `charts/app/`. The [release workflow](../../.github/workflows/helm-app-release.yml) verifies the `helm-app-vX.Y.Z` tag against [Chart.yaml](../../charts/app/Chart.yaml) before pushing the OCI package to GHCR.

[Install the chart](../../charts/app/README.md) · [Release guide](../../RELEASING.md)
