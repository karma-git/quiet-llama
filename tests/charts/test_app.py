#!/usr/bin/env python3
"""Contract, render, and negative schema tests for charts/app."""

from pathlib import Path
import subprocess
import unittest
import yaml


ROOT = Path(__file__).resolve().parents[2]
CHART = str(ROOT / "charts" / "app")


def helm_template(release: str, values: dict, expect_error: bool = False):
    cmd = ["helm", "template", release, CHART, "-f", "-"]
    res = subprocess.run(
        cmd,
        input=yaml.safe_dump(values),
        capture_output=True,
        text=True,
    )
    if expect_error:
        assert (
            res.returncode != 0
        ), f"Expected helm template to fail for {release}, but it succeeded:\n{res.stdout}"
        return res.stderr
    assert res.returncode == 0, f"helm template failed for {release}:\n{res.stderr}"
    return [d for d in yaml.safe_load_all(res.stdout) if d is not None]


def by_kind(docs, kind):
    return [d for d in docs if d.get("kind") == kind]


class AppChartTests(unittest.TestCase):
    def test_public_gateway_isolation(self):
        for name in ("grpc", "mcp", "internal"):
            route = {
                "enabled": True,
                "gatewayRef": {"name": "external", "namespace": "edge"},
                "hostnames": ["app.example.org"],
            }
            err = helm_template(
                "items",
                {
                    "image": {"repository": "example.org/items", "tag": "v1"},
                    "routes": {"public": route, name: route},
                    "ports": {"mcp": {"enabled": True}},
                },
                expect_error=True,
            )
            self.assertIn("must not share a Gateway", err)

    def test_minimal_go_appkit_service_cluster_agnostic_defaults(self):
        docs = helm_template(
            "orders",
            {"image": {"repository": "ghcr.io/acme/orders", "tag": "v1.2.3"}},
        )
        # Cluster-agnostic defaults: no ServiceMonitor (Prometheus CRD) by default.
        kinds = {d["kind"] for d in docs}
        self.assertEqual(
            kinds,
            {"ServiceAccount", "Deployment", "Service", "NetworkPolicy"},
        )

        dep = by_kind(docs, "Deployment")[0]
        self.assertEqual(dep["metadata"]["name"], "orders")
        # backstage.io/kubernetes-id is omitted unless explicitly configured.
        self.assertNotIn("backstage.io/kubernetes-id", dep["metadata"]["labels"])
        pod = dep["spec"]["template"]["spec"]
        self.assertIs(pod["automountServiceAccountToken"], False)
        self.assertIs(pod["securityContext"]["runAsNonRoot"], True)
        self.assertEqual(pod["securityContext"]["seccompProfile"]["type"], "RuntimeDefault")
        self.assertEqual(pod["terminationGracePeriodSeconds"], 30)
        self.assertNotIn("restartPolicy", pod)
        self.assertEqual(len(pod["topologySpreadConstraints"]), 1)

        container = pod["containers"][0]
        self.assertEqual(container["name"], "app")
        self.assertEqual(container["image"], "ghcr.io/acme/orders:v1.2.3")
        self.assertEqual(container["args"], ["serve"])
        self.assertIs(container["securityContext"]["readOnlyRootFilesystem"], True)
        self.assertIs(container["securityContext"]["allowPrivilegeEscalation"], False)
        self.assertEqual(container["securityContext"]["capabilities"]["drop"], ["ALL"])

        # 4 default ports enabled (mcp strictly opt-in -> off by default)
        cports = {p["name"]: p["containerPort"] for p in container["ports"]}
        self.assertEqual(
            cports,
            {"http": 8080, "grpc": 8081, "http-internal": 8082, "admin": 9090},
        )

        env = {e["name"]: e["value"] for e in container["env"]}
        self.assertEqual(env["HTTP_PORT"], "8080")
        self.assertEqual(env["GRPC_PORT"], "8081")
        self.assertEqual(env["HTTP_INTERNAL_PORT"], "8082")
        self.assertEqual(env["ADMIN_PORT"], "9090")
        self.assertNotIn("MCP_ENABLED", env)
        self.assertEqual(env["OTEL_SERVICE_NAME"], "orders")

        # Probes target admin port and startupProbe preserves initialDelaySeconds
        self.assertEqual(
            container["livenessProbe"]["httpGet"], {"path": "/healthz", "port": "admin"}
        )
        self.assertEqual(
            container["readinessProbe"]["httpGet"], {"path": "/readyz", "port": "admin"}
        )
        self.assertEqual(
            container["startupProbe"]["httpGet"], {"path": "/healthz", "port": "admin"}
        )
        self.assertEqual(container["startupProbe"]["initialDelaySeconds"], 2)

        # Service exposes matching appProtocols and strictly ClusterIP
        svc = by_kind(docs, "Service")[0]
        self.assertEqual(svc["spec"]["type"], "ClusterIP")
        sports = {p["name"]: (p["port"], p["appProtocol"]) for p in svc["spec"]["ports"]}
        self.assertEqual(
            sports,
            {
                "http": (8080, "http"),
                "grpc": (8081, "grpc"),
                "http-internal": (8082, "http"),
                "admin": (9090, "http"),
            },
        )

        # Default-deny NetworkPolicy baseline: only DNS egress by default (no Istio/Prometheus assumptions).
        np = by_kind(docs, "NetworkPolicy")[0]
        self.assertEqual(np["spec"]["policyTypes"], ["Ingress", "Egress"])
        self.assertNotIn("ingress", np["spec"])
        egress_ports = {p["port"] for r in np["spec"]["egress"] for p in r["ports"]}
        self.assertEqual(egress_ports, {53})

    def test_full_go_service_with_rollout_routes_migration_and_sealed_secrets(self):
        private = {"name": "istio-gateway-private", "namespace": "istio-system"}
        public = {"name": "istio-gateway-external", "namespace": "istio-system"}
        values = {
            "image": {"repository": "ghcr.io/acme/orders", "tag": "v2.0.0"},
            "workload": {"kind": "Rollout"},
            "reloader": {"enabled": True},
            "backstage": {"kubernetesId": "orders-api", "system": "checkout"},
            "ports": {"mcp": {"enabled": True}},
            "metrics": {"enabled": True},
            "routes": {
                "public": {
                    "enabled": True,
                    "gatewayRef": public,
                    "hostnames": ["api.example.com"],
                    "pathPrefix": "/v1/orders",
                },
                "grpc": {
                    "enabled": True,
                    "gatewayRef": private,
                    "hostnames": ["orders-grpc.internal.example.com"],
                },
                "internal": {
                    "enabled": True,
                    "gatewayRef": private,
                    "hostnames": ["orders.internal.example.com"],
                },
                "mcp": {
                    "enabled": True,
                    "gatewayRef": private,
                    "hostnames": ["orders-mcp.internal.example.com"],
                },
            },
            "migration": {"enabled": True, "hook": "argocd"},
            "sealedSecrets": {
                "orders-db": {
                    "scope": "strict",
                    "encryptedData": {"dsn": "AgBy3i4OJSWK+PiTySYZZA9rO43cGDEq"},
                },
                "orders-shared": {
                    "scope": "namespace-wide",
                    "encryptedData": {"endpoint_token": "AgCz999ENCRYPTED"},
                },
            },
            "secretFiles": [
                {"env": "POSTGRES_DSN_FILE", "secretName": "orders-db", "key": "dsn"},
            ],
            "envFromSecrets": ["orders-shared"],
            "env": {"LOG_LEVEL": "debug"},
            "otel": {"endpoint": "otel-collector.monitoring:4317"},
            "pdb": {"enabled": True, "minAvailable": 1},
            "hpa": {"enabled": True, "minReplicas": 2, "maxReplicas": 8},
            "networkPolicy": {
                "allowAmbientHbone": True,
                "allowIstiod": True,
                "egress": [
                    {
                        "to": [
                            {
                                "namespaceSelector": {
                                    "matchLabels": {"kubernetes.io/metadata.name": "databases"}
                                }
                            }
                        ],
                        "ports": [{"protocol": "TCP", "port": 5432}],
                    }
                ],
            },
            "authorizationPolicy": {
                "enabled": True,
                "rules": [
                    {
                        "principals": ["cluster.local/ns/apps/sa/checkout"],
                        "ports": [8081, 8082],
                    }
                ],
            },
        }
        docs = helm_template("orders", values)

        # Argo Rollout instead of Deployment, no static replicas when HPA is enabled
        self.assertEqual(len(by_kind(docs, "Deployment")), 0)
        rollout = by_kind(docs, "Rollout")[0]
        self.assertNotIn("replicas", rollout["spec"])
        self.assertEqual(rollout["metadata"]["annotations"]["reloader.stakater.com/auto"], "true")
        self.assertEqual(rollout["metadata"]["labels"]["backstage.io/kubernetes-id"], "orders-api")
        self.assertEqual(rollout["metadata"]["labels"]["app.kubernetes.io/part-of"], "checkout")

        container = rollout["spec"]["template"]["spec"]["containers"][0]
        env = {e["name"]: e["value"] for e in container["env"]}
        self.assertEqual(env["MCP_ENABLED"], "true")
        self.assertEqual(env["MCP_PORT"], "8083")
        self.assertEqual(env["POSTGRES_DSN_FILE"], "/var/run/secrets/app/orders-db/dsn")
        self.assertEqual(env["OTEL_EXPORTER_OTLP_ENDPOINT"], "otel-collector.monitoring:4317")
        self.assertEqual(env["LOG_LEVEL"], "debug")

        # Volume mounts for secretFiles (0400 readOnly)
        mounts = {m["mountPath"]: m["readOnly"] for m in container["volumeMounts"]}
        self.assertIs(mounts["/var/run/secrets/app/orders-db"], True)

        # Opt-in ServiceMonitor
        sm = by_kind(docs, "ServiceMonitor")[0]
        self.assertEqual(sm["spec"]["endpoints"][0]["port"], "admin")
        self.assertEqual(sm["spec"]["endpoints"][0]["path"], "/metrics")

        # PreSync Migration Job reusing app.podTemplate
        job = by_kind(docs, "Job")[0]
        self.assertEqual(job["metadata"]["annotations"]["argocd.argoproj.io/hook"], "PreSync")
        self.assertEqual(
            job["metadata"]["annotations"]["argocd.argoproj.io/hook-delete-policy"],
            "BeforeHookCreation",
        )
        job_pod = job["spec"]["template"]["spec"]
        self.assertEqual(job_pod["restartPolicy"], "Never")
        self.assertNotIn("topologySpreadConstraints", job_pod)
        job_c = job_pod["containers"][0]
        self.assertEqual(job_c["name"], "migrate")
        self.assertNotIn("command", job_c)
        self.assertEqual(job_c["args"], ["migrate", "up"])
        self.assertNotIn("ports", job_c)
        self.assertNotIn("livenessProbe", job_c)
        job_env = {e["name"]: e["value"] for e in job_c["env"]}
        self.assertEqual(job_env["POSTGRES_DSN_FILE"], "/var/run/secrets/app/orders-db/dsn")

        # Gateway API routes stitched strictly to their designated ports
        http_routes = {r["metadata"]["name"]: r for r in by_kind(docs, "HTTPRoute")}
        self.assertEqual(set(http_routes.keys()), {"orders-public", "orders-internal", "orders-mcp"})
        self.assertEqual(
            http_routes["orders-public"]["metadata"]["labels"]["app.karma-git.github.io/route-contour"],
            "public",
        )
        self.assertEqual(
            http_routes["orders-public"]["spec"]["parentRefs"][0]["name"],
            "istio-gateway-external",
        )
        self.assertEqual(
            http_routes["orders-public"]["spec"]["rules"][0]["backendRefs"][0]["port"], 8080
        )
        self.assertEqual(
            http_routes["orders-internal"]["metadata"]["labels"]["app.karma-git.github.io/route-contour"],
            "internal-http",
        )
        self.assertEqual(
            http_routes["orders-internal"]["spec"]["parentRefs"][0]["name"],
            "istio-gateway-private",
        )
        self.assertEqual(
            http_routes["orders-internal"]["spec"]["rules"][0]["backendRefs"][0]["port"], 8082
        )
        self.assertEqual(
            http_routes["orders-mcp"]["metadata"]["labels"]["app.karma-git.github.io/route-contour"],
            "internal-mcp",
        )
        self.assertEqual(
            http_routes["orders-mcp"]["spec"]["parentRefs"][0]["name"],
            "istio-gateway-private",
        )
        self.assertEqual(
            http_routes["orders-mcp"]["spec"]["rules"][0]["backendRefs"][0]["port"], 8083
        )

        grpc_route = by_kind(docs, "GRPCRoute")[0]
        self.assertEqual(grpc_route["metadata"]["name"], "orders-grpc")
        self.assertEqual(
            grpc_route["metadata"]["labels"]["app.karma-git.github.io/route-contour"],
            "internal-grpc",
        )
        self.assertEqual(grpc_route["spec"]["parentRefs"][0]["name"], "istio-gateway-private")
        self.assertEqual(grpc_route["spec"]["rules"][0]["backendRefs"][0]["port"], 8081)

        # NetworkPolicy allows opt-in Istio/metrics, route ports, OTLP, and explicit Postgres egress
        np = by_kind(docs, "NetworkPolicy")[0]
        ingress_ports = {p["port"] for r in np["spec"]["ingress"] for p in r["ports"]}
        egress_ports = {p["port"] for r in np["spec"]["egress"] for p in r["ports"]}
        self.assertTrue({15008, 9090, 8080, 8081, 8082, 8083} <= ingress_ports)
        self.assertTrue({53, 15012, 15017, 15008, 4317, 4318, 5432} <= egress_ports)

        # L4 ztunnel AuthorizationPolicy
        authz = by_kind(docs, "AuthorizationPolicy")[0]
        self.assertEqual(authz["spec"]["action"], "ALLOW")
        self.assertEqual(
            authz["spec"]["rules"],
            [
                {
                    "from": [{"source": {"principals": ["cluster.local/ns/apps/sa/checkout"]}}],
                    "to": [{"operation": {"ports": ["8081", "8082"]}}],
                }
            ],
        )

        # SealedSecrets
        sealed = {s["metadata"]["name"]: s for s in by_kind(docs, "SealedSecret")}
        self.assertEqual(set(sealed.keys()), {"orders-db", "orders-shared"})
        self.assertNotIn("annotations", sealed["orders-db"]["metadata"])
        self.assertEqual(
            sealed["orders-shared"]["metadata"]["annotations"]["sealedsecrets.bitnami.com/namespace-wide"],
            "true",
        )

        # HPA targets Rollout
        hpa = by_kind(docs, "HorizontalPodAutoscaler")[0]
        self.assertEqual(hpa["spec"]["scaleTargetRef"]["kind"], "Rollout")
        self.assertEqual(len(by_kind(docs, "PodDisruptionBudget")), 1)

    def test_statefulset_daemonset_job_and_cronjob_workloads(self):
        # StatefulSet with headless Service + volumeClaimTemplates + HPA
        sts_docs = helm_template(
            "indexer",
            {
                "image": {"repository": "ghcr.io/acme/indexer", "tag": "v1.0.0"},
                "workload": {
                    "kind": "StatefulSet",
                    "statefulSet": {
                        "podManagementPolicy": "Parallel",
                        "volumeClaimTemplates": [
                            {
                                "metadata": {"name": "data"},
                                "spec": {
                                    "accessModes": ["ReadWriteOnce"],
                                    "resources": {"requests": {"storage": "10Gi"}},
                                },
                            }
                        ],
                    },
                },
                "service": {"clusterIP": "None"},
                "hpa": {"enabled": True, "minReplicas": 3, "maxReplicas": 6},
            },
        )
        sts = by_kind(sts_docs, "StatefulSet")[0]
        self.assertEqual(sts["spec"]["serviceName"], "indexer")
        self.assertEqual(sts["spec"]["podManagementPolicy"], "Parallel")
        self.assertEqual(len(sts["spec"]["volumeClaimTemplates"]), 1)
        self.assertNotIn("replicas", sts["spec"])
        self.assertEqual(by_kind(sts_docs, "Service")[0]["spec"]["clusterIP"], "None")
        self.assertEqual(
            by_kind(sts_docs, "HorizontalPodAutoscaler")[0]["spec"]["scaleTargetRef"]["kind"],
            "StatefulSet",
        )

        # DaemonSet (no topologySpreadConstraints)
        ds_docs = helm_template(
            "node-agent",
            {
                "image": {"repository": "ghcr.io/acme/node-agent", "tag": "v1.0.0"},
                "workload": {"kind": "DaemonSet"},
            },
        )
        ds = by_kind(ds_docs, "DaemonSet")[0]
        self.assertNotIn("topologySpreadConstraints", ds["spec"]["template"]["spec"])
        self.assertEqual(ds["spec"]["template"]["spec"]["containers"][0]["name"], "app")

        # Job (auto-disables Service & ServiceMonitor, sets restartPolicy, omits ports/probes)
        job_docs = helm_template(
            "backfill",
            {
                "image": {"repository": "ghcr.io/acme/backfill", "tag": "v1.0.0"},
                "workload": {
                    "kind": "Job",
                    "job": {"restartPolicy": "OnFailure", "backoffLimit": 5},
                },
                "args": ["run-backfill"],
                "secretFiles": [
                    {"env": "DB_DSN_FILE", "secretName": "backfill-db", "key": "dsn"}
                ],
            },
        )
        self.assertEqual(
            {d["kind"] for d in job_docs}, {"ServiceAccount", "Job", "NetworkPolicy"}
        )
        job = by_kind(job_docs, "Job")[0]
        self.assertEqual(job["spec"]["backoffLimit"], 5)
        jpod = job["spec"]["template"]["spec"]
        self.assertEqual(jpod["restartPolicy"], "OnFailure")
        self.assertNotIn("terminationGracePeriodSeconds", jpod)
        self.assertEqual(jpod["containers"][0]["args"], ["run-backfill"])
        self.assertNotIn("ports", jpod["containers"][0])
        self.assertNotIn("livenessProbe", jpod["containers"][0])
        self.assertTrue(any(e["name"] == "DB_DSN_FILE" for e in jpod["containers"][0]["env"]))

        # CronJob (auto-disables Service & ServiceMonitor, renders schedule/timeZone/jobTemplate)
        cj_docs = helm_template(
            "nightly-cleanup",
            {
                "image": {"repository": "ghcr.io/acme/cleanup", "tag": "v1.0.0"},
                "workload": {
                    "kind": "CronJob",
                    "cronJob": {
                        "schedule": "0 3 * * *",
                        "timeZone": "UTC",
                        "concurrencyPolicy": "Replace",
                    },
                },
                "args": ["cleanup"],
            },
        )
        self.assertEqual(
            {d["kind"] for d in cj_docs}, {"ServiceAccount", "CronJob", "NetworkPolicy"}
        )
        cj = by_kind(cj_docs, "CronJob")[0]
        self.assertEqual(cj["spec"]["schedule"], "0 3 * * *")
        self.assertEqual(cj["spec"]["timeZone"], "UTC")
        self.assertEqual(cj["spec"]["concurrencyPolicy"], "Replace")
        cjpod = cj["spec"]["jobTemplate"]["spec"]["template"]["spec"]
        self.assertEqual(cjpod["restartPolicy"], "Never")
        self.assertEqual(cjpod["containers"][0]["args"], ["cleanup"])

    def test_appkit_defaults_false_clean_slate_and_explicit_overrides(self):
        # Minimal non-Go workload with appkitDefaults=false injects no args, ports, probes, env, or Service.
        worker_docs = helm_template(
            "queue-worker",
            {
                "appkitDefaults": False,
                "image": {"repository": "ghcr.io/acme/worker", "tag": "v1.0.0"},
            },
        )
        self.assertEqual(
            {d["kind"] for d in worker_docs}, {"ServiceAccount", "Deployment", "NetworkPolicy"}
        )
        w_container = by_kind(worker_docs, "Deployment")[0]["spec"]["template"]["spec"]["containers"][0]
        self.assertNotIn("args", w_container)
        self.assertNotIn("ports", w_container)
        self.assertNotIn("env", w_container)
        self.assertNotIn("livenessProbe", w_container)
        self.assertNotIn("readinessProbe", w_container)
        self.assertNotIn("startupProbe", w_container)

        # Explicit args: [] with appkitDefaults=true omits args cleanly while retaining appkit ports/probes.
        no_args_docs = helm_template(
            "custom-entry",
            {
                "appkitDefaults": True,
                "image": {"repository": "ghcr.io/acme/api", "tag": "v1.0.0"},
                "args": [],
            },
        )
        na_container = by_kind(no_args_docs, "Deployment")[0]["spec"]["template"]["spec"]["containers"][0]
        self.assertNotIn("args", na_container)
        self.assertIn("ports", na_container)
        self.assertIn("livenessProbe", na_container)

    def test_non_go_workload_with_extradeploy_ingress_and_controller_netpol(self):
        values = {
            "appkitDefaults": False,
            "image": {"repository": "nginxinc/nginx-unprivileged", "tag": "1.27"},
            "command": ["nginx"],
            "args": ["-g", "daemon off;"],
            "ports": {
                "http": {"enabled": True, "port": 8080},
                "extra": [{"name": "metrics", "port": 9113}],
            },
            "probes": {
                "liveness": {"enabled": True, "path": "/", "port": "http"},
                "readiness": {"enabled": True, "path": "/", "port": "http"},
            },
            "routes": {
                "ingress": {
                    "enabled": True,
                    "className": "nginx",
                    "hosts": [{"host": "web.example.com", "paths": [{"path": "/"}]}],
                }
            },
            "networkPolicy": {
                "ingressController": {
                    "namespace": "ingress-nginx",
                    "podLabels": {"app.kubernetes.io/name": "ingress-nginx"},
                }
            },
            "extraDeploy": [
                {
                    "apiVersion": "v1",
                    "kind": "ConfigMap",
                    "metadata": {"name": '{{ include "app.fullname" . }}-extra-map'},
                    "data": {"service": "{{ .Release.Name }}"},
                },
                (
                    "apiVersion: batch/v1\n"
                    "kind: CronJob\n"
                    "metadata:\n"
                    '  name: {{ include "app.fullname" . }}-companion-cron\n'
                    "spec:\n"
                    '  schedule: "0 * * * *"\n'
                    "  jobTemplate:\n"
                    "    spec:\n"
                    "      template:\n"
                    '        {{- include "app.podTemplate" (dict "root" $ "isJob" true "args" (list "cache-warm")) | nindent 8 }}\n'
                ),
            ],
        }
        docs = helm_template("portal-web", values)
        dep = by_kind(docs, "Deployment")[0]
        container = dep["spec"]["template"]["spec"]["containers"][0]
        self.assertNotIn("env", container)
        self.assertEqual(container["command"], ["nginx"])
        self.assertEqual(container["args"], ["-g", "daemon off;"])
        self.assertEqual({p["name"] for p in container["ports"]}, {"http", "metrics"})
        self.assertIn("livenessProbe", container)
        self.assertIn("readinessProbe", container)
        self.assertNotIn("startupProbe", container)
        self.assertEqual(len(by_kind(docs, "ServiceMonitor")), 0)

        ing = by_kind(docs, "Ingress")[0]
        self.assertEqual(ing["spec"]["ingressClassName"], "nginx")
        self.assertEqual(
            ing["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"]["port"]["number"],
            8080,
        )

        # NetworkPolicy allows configured ingressController selector on http port
        np = by_kind(docs, "NetworkPolicy")[0]
        self.assertEqual(
            np["spec"]["ingress"],
            [
                {
                    "from": [
                        {
                            "namespaceSelector": {
                                "matchLabels": {"kubernetes.io/metadata.name": "ingress-nginx"}
                            },
                            "podSelector": {
                                "matchLabels": {"app.kubernetes.io/name": "ingress-nginx"}
                            },
                        }
                    ],
                    "ports": [{"protocol": "TCP", "port": 8080}],
                }
            ],
        )

        cm = by_kind(docs, "ConfigMap")[0]
        self.assertEqual(cm["metadata"]["name"], "portal-web-extra-map")
        self.assertEqual(cm["data"]["service"], "portal-web")

        # Companion CronJob inside extraDeploy reuses app.podTemplate
        cj = by_kind(docs, "CronJob")[0]
        self.assertEqual(cj["metadata"]["name"], "portal-web-companion-cron")
        self.assertEqual(
            cj["spec"]["jobTemplate"]["spec"]["template"]["spec"]["containers"][0]["args"],
            ["cache-warm"],
        )

    def test_env_var_deduplication_and_precedence(self):
        docs = helm_template(
            "orders",
            {
                "appkitDefaults": True,
                "image": {"repository": "ghcr.io/acme/orders", "tag": "v1.0.0"},
                "secretFiles": [
                    {"env": "SERVICE_NAME", "secretName": "svc-sec", "key": "name"},
                    {"env": "OTEL_SERVICE_NAME", "secretName": "otel-sec", "key": "name"},
                    {"env": "POSTGRES_DSN_FILE", "secretName": "db-sec", "key": "dsn"},
                ],
                "env": {
                    "OTEL_SERVICE_NAME": "custom-otel-name",
                    "HTTP_PORT": "9999",
                    "EXTRA_FLAG": "enabled",
                },
            },
        )
        container = by_kind(docs, "Deployment")[0]["spec"]["template"]["spec"]["containers"][0]
        names = [e["name"] for e in container["env"]]
        # Strictly deduplicated
        self.assertEqual(len(names), len(set(names)), f"Duplicate env vars found: {names}")
        env = {e["name"]: e["value"] for e in container["env"]}
        # Precedence: values.env > secretFiles > appkitDefaults
        self.assertEqual(env["OTEL_SERVICE_NAME"], "custom-otel-name")
        self.assertEqual(env["HTTP_PORT"], "9999")
        self.assertEqual(env["SERVICE_NAME"], "/var/run/secrets/app/svc-sec/name")
        self.assertEqual(env["POSTGRES_DSN_FILE"], "/var/run/secrets/app/db-sec/dsn")
        self.assertEqual(env["EXTRA_FLAG"], "enabled")
        self.assertEqual(env["GRPC_PORT"], "8081")

    def test_traefik_routes_tls_entrypoints_middlewares_and_networkpolicy(self):
        docs = helm_template(
            "orders",
            {
                "image": {"repository": "ghcr.io/example-org/orders", "tag": "v0.1.0"},
                "ports": {"mcp": {"enabled": True}},
                "routes": {
                    "tlsSecretName": "orders-tls",
                    "public": {
                        "enabled": True,
                        "hostnames": ["api.example.com"],
                        "pathPrefix": "/v1/orders",
                        "entryPoints": ["web"],
                        "tls": False,
                        "middlewares": [
                            {"name": "rate-limit"},
                            {"name": "cors", "namespace": "traefik"},
                        ],
                    },
                    "grpc": {
                        "enabled": True,
                        "hostnames": ["orders-grpc.internal.example.com"],
                        "tlsSecretName": "grpc-custom-tls",
                    },
                    "internal": {
                        "enabled": True,
                        "hostnames": ["orders.internal.example.com"],
                    },
                    "mcp": {
                        "enabled": True,
                        "hostnames": ["agent.example.org", "tools.example.org"],
                        "tls": {"certResolver": "letsencrypt"},
                    },
                },
                "networkPolicy": {
                    "traefik": {
                        "namespace": "edge-traefik",
                        "podLabels": {"app": "traefik-edge"},
                    }
                },
            },
        )
        kinds = {d["kind"] for d in docs}
        self.assertTrue(
            {"Deployment", "Service", "ServiceAccount", "NetworkPolicy", "IngressRoute"} <= kinds
        )
        self.assertFalse(kinds & {"HTTPRoute", "GRPCRoute", "Ingress"})

        routes = {r["metadata"]["name"]: r["spec"] for r in by_kind(docs, "IngressRoute")}
        # public: explicit web entrypoint, tls disabled, middlewares attached
        pub = routes["orders-public"]
        self.assertEqual(pub["entryPoints"], ["web"])
        self.assertNotIn("tls", pub)
        self.assertEqual(
            pub["routes"][0]["middlewares"],
            [{"name": "rate-limit"}, {"name": "cors", "namespace": "traefik"}],
        )
        self.assertIn('PathPrefix("/v1/orders")', pub["routes"][0]["match"])
        self.assertEqual(pub["routes"][0]["services"][0]["port"], 8080)

        # internal: default websecure entrypoint, fallback to routes.tlsSecretName
        internal = routes["orders-internal"]
        self.assertEqual(internal["entryPoints"], ["websecure"])
        self.assertEqual(internal["tls"], {"secretName": "orders-tls"})
        self.assertNotIn("middlewares", internal["routes"][0])
        self.assertEqual(internal["routes"][0]["services"][0]["port"], 8082)

        # grpc: default websecure entrypoint, per-route tlsSecretName overrides fallback, h2c
        grpc = routes["orders-grpc"]
        self.assertEqual(grpc["entryPoints"], ["websecure"])
        self.assertEqual(grpc["tls"], {"secretName": "grpc-custom-tls"})
        self.assertEqual(grpc["routes"][0]["services"][0]["port"], 8081)
        self.assertEqual(grpc["routes"][0]["services"][0]["scheme"], "h2c")

        # mcp: map-style tls inherits fallback secretName alongside certResolver
        mcp = routes["orders-mcp"]
        self.assertEqual(mcp["entryPoints"], ["websecure"])
        self.assertEqual(
            mcp["tls"], {"certResolver": "letsencrypt", "secretName": "orders-tls"}
        )
        self.assertEqual(len(mcp["routes"]), 2)
        for rule in mcp["routes"]:
            self.assertIn('PathPrefix("/mcp")', rule["match"])
            self.assertEqual(rule["services"][0]["port"], 8083)

        # Custom networkPolicy.traefik selector applied to all 4 route ports
        np_rules = by_kind(docs, "NetworkPolicy")[0]["spec"]["ingress"]
        traefik_ports = {
            rule["ports"][0]["port"]
            for rule in np_rules
            if rule["from"][0]["namespaceSelector"]["matchLabels"].get(
                "kubernetes.io/metadata.name"
            )
            == "edge-traefik"
            and rule["from"][0]["podSelector"]["matchLabels"] == {"app": "traefik-edge"}
        }
        self.assertEqual(traefik_ports, {8080, 8081, 8082, 8083})

        # Default Traefik route with empty tlsSecretName emits tls: {} and default entryPoints: ["websecure"]
        default_tls = helm_template(
            "simple",
            {
                "image": {"repository": "example/simple", "tag": "v1"},
                "routes": {"public": {"enabled": True, "hostnames": ["simple.example.org"]}},
            },
        )
        (simple_ir,) = by_kind(default_tls, "IngressRoute")
        self.assertEqual(simple_ir["spec"]["entryPoints"], ["websecure"])
        self.assertEqual(simple_ir["spec"]["tls"], {})
        simple_np = by_kind(default_tls, "NetworkPolicy")[0]
        self.assertEqual(
            simple_np["spec"]["ingress"],
            [
                {
                    "from": [
                        {
                            "namespaceSelector": {
                                "matchLabels": {"kubernetes.io/metadata.name": "traefik"}
                            },
                            "podSelector": {
                                "matchLabels": {"app.kubernetes.io/name": "traefik"}
                            },
                        }
                    ],
                    "ports": [{"protocol": "TCP", "port": 8080}],
                }
            ],
        )

        for invalid, field in [
            ({"tlsSecretName": 42}, "tlsSecretName"),
            ({"tlsSecretNam": "x"}, "tlsSecretNam"),
            ({"internal": {"enabled": True}}, "hostnames"),
            ({"internal": {"enabled": True, "hostnames": ["x`) || Path(`/"]}}, "hostnames"),
            (
                {"public": {"enabled": True, "hostnames": ["a.example.org"], "entryPoints": []}},
                "entryPoints",
            ),
            (
                {
                    "public": {
                        "enabled": True,
                        "hostnames": ["a.example.org"],
                        "middlewares": [{}],
                    }
                },
                "middlewares",
            ),
        ]:
            err = helm_template(
                "orders",
                {"image": {"repository": "example/orders", "tag": "v1"}, "routes": invalid},
                expect_error=True,
            )
            self.assertIn(field, err)

    def test_migration_hooks_command_override_and_netpol_labels(self):
        # Default hook is "helm" and pod preserves selector labels matching NetworkPolicy.
        docs_default = helm_template(
            "billing-api",
            {
                "image": {"repository": "ghcr.io/acme/billing-api", "tag": "v1.0.0"},
                "appkitDefaults": False,
                "command": ["uvicorn"],
                "args": ["app.main:app", "--host=0.0.0.0"],
                "migration": {"enabled": True},
            },
        )
        dep_c = by_kind(docs_default, "Deployment")[0]["spec"]["template"]["spec"]["containers"][0]
        self.assertEqual(dep_c["command"], ["uvicorn"])
        job = by_kind(docs_default, "Job")[0]
        self.assertEqual(
            job["metadata"]["annotations"],
            {
                "helm.sh/hook": "pre-install,pre-upgrade",
                "helm.sh/hook-delete-policy": "before-hook-creation",
            },
        )
        np = by_kind(docs_default, "NetworkPolicy")[0]
        pod_labels = job["spec"]["template"]["metadata"]["labels"]
        self.assertTrue(
            np["spec"]["podSelector"]["matchLabels"].items() <= pod_labels.items(),
            f"Migration pod labels {pod_labels} do not match NetworkPolicy selector {np['spec']['podSelector']}",
        )
        self.assertEqual(pod_labels["app.kubernetes.io/component"], "migration")

        job_c = job["spec"]["template"]["spec"]["containers"][0]
        self.assertNotIn("command", job_c)
        self.assertEqual(job_c["args"], ["migrate", "up"])

        # hook: argocd + custom migration.command + migration.args
        docs_argocd = helm_template(
            "billing-api",
            {
                "image": {"repository": "ghcr.io/acme/billing-api", "tag": "v1.0.0"},
                "command": ["uvicorn"],
                "args": ["app.main:app"],
                "migration": {
                    "enabled": True,
                    "hook": "argocd",
                    "command": ["alembic"],
                    "args": ["upgrade", "head"],
                },
                "secretFiles": [
                    {"env": "DATABASE_URL_FILE", "secretName": "billing-db", "key": "dsn"}
                ],
            },
        )
        argocd_job = by_kind(docs_argocd, "Job")[0]
        self.assertEqual(
            argocd_job["metadata"]["annotations"],
            {
                "argocd.argoproj.io/hook": "PreSync",
                "argocd.argoproj.io/hook-delete-policy": "BeforeHookCreation",
            },
        )
        custom_c = argocd_job["spec"]["template"]["spec"]["containers"][0]
        self.assertEqual(custom_c["command"], ["alembic"])
        self.assertEqual(custom_c["args"], ["upgrade", "head"])
        self.assertIs(custom_c["securityContext"]["readOnlyRootFilesystem"], True)
        self.assertTrue(any(e["name"] == "DATABASE_URL_FILE" for e in custom_c["env"]))

        # hook: none omits annotations cleanly and empty args omits args while keeping command.
        docs_none = helm_template(
            "billing-api",
            {
                "image": {"repository": "ghcr.io/acme/billing-api", "tag": "v1.0.0"},
                "migration": {
                    "enabled": True,
                    "hook": "none",
                    "command": ["/app/scripts/run-migrations.sh"],
                    "args": [],
                },
            },
        )
        none_job = by_kind(docs_none, "Job")[0]
        self.assertNotIn("annotations", none_job["metadata"])
        cmd_only_c = none_job["spec"]["template"]["spec"]["containers"][0]
        self.assertEqual(cmd_only_c["command"], ["/app/scripts/run-migrations.sh"])
        self.assertNotIn("args", cmd_only_c)

        docs_disabled = helm_template(
            "billing-api",
            {
                "image": {"repository": "ghcr.io/acme/billing-api", "tag": "v1.0.0"},
                "migration": {"enabled": False, "command": ["alembic"]},
            },
        )
        self.assertFalse(by_kind(docs_disabled, "Job"))

    def test_immutable_digest_and_migration_isolation(self):
        digest = "sha256:" + "a" * 64
        docs = helm_template(
            "orders",
            {
                "image": {
                    "repository": "ghcr.io/example-org/orders",
                    "tag": "v1.0.0",
                    "digest": digest,
                },
                "secretFiles": [
                    {"secretName": "orders-app-pg", "key": "dsn", "env": "POSTGRES_DSN_FILE"},
                ],
                "migration": {
                    "enabled": True,
                    "serviceAccountName": "orders-migrator",
                    "secretFiles": [
                        {"secretName": "orders-mig-pg", "key": "dsn", "env": "POSTGRES_DSN_FILE"},
                    ],
                },
            },
        )
        (dep,) = by_kind(docs, "Deployment")
        (job,) = by_kind(docs, "Job")

        dep_pod = dep["spec"]["template"]["spec"]
        job_pod = job["spec"]["template"]["spec"]

        # Digest takes precedence over tag for deterministic immutable deployments.
        self.assertEqual(dep_pod["containers"][0]["image"], f"ghcr.io/example-org/orders@{digest}")
        self.assertEqual(job_pod["containers"][0]["image"], f"ghcr.io/example-org/orders@{digest}")

        # Digest-only (without tag) is also valid.
        digest_only = helm_template(
            "orders",
            {"image": {"repository": "ghcr.io/example-org/orders", "digest": digest}},
        )
        self.assertEqual(
            by_kind(digest_only, "Deployment")[0]["spec"]["template"]["spec"]["containers"][0]["image"],
            f"ghcr.io/example-org/orders@{digest}",
        )

        # Migration Job uses its dedicated ServiceAccount and migrator Secret; runtime pod never sees migrator credentials.
        self.assertEqual(dep_pod["serviceAccountName"], "orders")
        self.assertEqual(job_pod["serviceAccountName"], "orders-migrator")
        self.assertEqual([v["secret"]["secretName"] for v in dep_pod["volumes"]], ["orders-app-pg"])
        self.assertEqual([v["secret"]["secretName"] for v in job_pod["volumes"]], ["orders-mig-pg"])
        dep_env = {e["name"]: e["value"] for e in dep_pod["containers"][0]["env"]}
        job_env = {e["name"]: e["value"] for e in job_pod["containers"][0]["env"]}
        self.assertEqual(dep_env["POSTGRES_DSN_FILE"], "/var/run/secrets/app/orders-app-pg/dsn")
        self.assertEqual(job_env["POSTGRES_DSN_FILE"], "/var/run/secrets/app/orders-mig-pg/dsn")

        # Reject malformed digest via JSON Schema.
        err = helm_template(
            "orders",
            {"image": {"repository": "ghcr.io/example-org/orders", "digest": "not-a-digest"}},
            expect_error=True,
        )
        self.assertIn("digest", err)

    def test_database_backend_swappability_keeps_workloads_identical(self):
        """Swapping PostgreSQL between managed RDS and in-cluster CNPG keeps Deployment, Service, and Job identical."""
        common = {
            "image": {"repository": "ghcr.io/example-org/orders", "digest": "sha256:" + "b" * 64},
            "serviceAccount": {"create": False, "name": "orders"},
            "metrics": {"enabled": False},
            "migration": {"enabled": True},
            "secretFiles": [
                {"secretName": "orders-pg", "key": "dsn", "env": "POSTGRES_DSN_FILE"},
                {"secretName": "orders-pg", "key": "ca.crt", "env": "POSTGRES_SSLROOTCERT"},
            ],
            "env": {"POSTGRES_SSLMODE": "verify-full"},
        }
        rds = {
            **common,
            "routes": {
                "internal": {
                    "enabled": True,
                    "gatewayRef": {"name": "staff", "namespace": "default", "sectionName": "web"},
                    "hostnames": ["orders.aws.example.org"],
                }
            },
            "networkPolicy": {
                "egress": [
                    {
                        "to": [{"ipBlock": {"cidr": "10.42.0.0/16"}}],
                        "ports": [{"protocol": "TCP", "port": 5432}],
                    }
                ]
            },
        }
        cnpg = {
            **common,
            "routes": {
                "internal": {
                    "enabled": True,
                    "gatewayRef": {"name": "internal", "namespace": "edge", "sectionName": "https"},
                    "hostnames": ["orders.dc.example.org"],
                }
            },
            "networkPolicy": {
                "egress": [
                    {
                        "to": [
                            {
                                "namespaceSelector": {
                                    "matchLabels": {
                                        "kubernetes.io/metadata.name": "data-services"
                                    }
                                }
                            }
                        ],
                        "ports": [{"protocol": "TCP", "port": 5432}],
                    }
                ]
            },
        }
        rds_docs = {d["kind"]: d for d in helm_template("orders", rds)}
        cnpg_docs = {d["kind"]: d for d in helm_template("orders", cnpg)}
        self.assertEqual(
            set(rds_docs), {"Deployment", "Service", "Job", "HTTPRoute", "NetworkPolicy"}
        )
        self.assertEqual(set(rds_docs), set(cnpg_docs))
        for kind in ("Deployment", "Service", "Job"):
            self.assertEqual(rds_docs[kind], cnpg_docs[kind], f"{kind} differed between RDS and CNPG")
        self.assertNotEqual(rds_docs["HTTPRoute"], cnpg_docs["HTTPRoute"])
        self.assertNotEqual(rds_docs["NetworkPolicy"], cnpg_docs["NetworkPolicy"])

    def test_negative_schema_and_guardrail_rejections(self):
        img = {"repository": "ghcr.io/a/b", "tag": "v1.0.0"}

        # 1. Missing required image.repository
        err = helm_template("bad1", {"image": {"tag": "v1.0.0"}}, expect_error=True)
        self.assertIn("repository", err)

        # 1b. Missing both image.tag and image.digest (disallow implicit :latest)
        err = helm_template("bad-latest", {"image": {"repository": "ghcr.io/a/b"}}, expect_error=True)
        self.assertTrue("image" in err and ("tag" in err or "digest" in err or "anyOf" in err), err)

        # 2. Unknown root property (additionalProperties: false)
        err = helm_template("bad2", {"image": img, "unknownKey": 123}, expect_error=True)
        self.assertTrue("unknownKey" in err or "additional" in err.lower(), err)

        # 3. Plaintext stringData inside sealedSecrets MUST be rejected by schema
        err = helm_template(
            "bad3",
            {
                "image": img,
                "sealedSecrets": {
                    "leak": {
                        "encryptedData": {"k": "enc"},
                        "stringData": {"sample_field": "unencrypted-fixture"},
                    }
                },
            },
            expect_error=True,
        )
        self.assertTrue("stringData" in err or "additional" in err.lower(), err)

        # 4. Plaintext data inside sealedSecrets MUST be rejected by schema
        err = helm_template(
            "bad4",
            {
                "image": img,
                "sealedSecrets": {"leak": {"data": {"sample_field": "ZHVtbXk="}}},
            },
            expect_error=True,
        )
        self.assertTrue("data" in err or "encryptedData" in err, err)

        # 5. Enabling routes.mcp without ports.mcp.enabled=true MUST fail
        err = helm_template(
            "bad5",
            {
                "image": img,
                "routes": {"mcp": {"enabled": True, "hostnames": ["mcp.internal"]}},
            },
            expect_error=True,
        )
        self.assertIn("ports.mcp.enabled", err)

        # 6. Enabling routes.public when ports.http.enabled=false MUST fail
        err = helm_template(
            "bad6",
            {
                "image": img,
                "ports": {"http": {"enabled": False}},
                "routes": {"public": {"enabled": True, "hostnames": ["api.example.com"]}},
            },
            expect_error=True,
        )
        self.assertIn("ports.http.enabled", err)

        # 6b. Enabling routes.public when appkitDefaults=false without enabling ports.http MUST fail
        err = helm_template(
            "bad6b",
            {
                "appkitDefaults": False,
                "image": img,
                "routes": {"public": {"enabled": True, "hostnames": ["api.example.com"]}},
            },
            expect_error=True,
        )
        self.assertIn("ports.http.enabled", err)

        # 7. Invalid workload.kind MUST be rejected by schema
        err = helm_template(
            "bad7",
            {
                "image": img,
                "workload": {"kind": "Pod"},
            },
            expect_error=True,
        )
        self.assertTrue("workload" in err or "kind" in err, err)

        # 8. HPA on DaemonSet MUST fail cleanly
        err = helm_template(
            "bad8",
            {
                "image": img,
                "workload": {"kind": "DaemonSet"},
                "hpa": {"enabled": True},
            },
            expect_error=True,
        )
        self.assertIn("hpa.enabled=true is not supported", err)

        # 9. PDB on CronJob MUST fail cleanly
        err = helm_template(
            "bad9",
            {
                "image": img,
                "workload": {"kind": "CronJob"},
                "pdb": {"enabled": True},
            },
            expect_error=True,
        )
        self.assertIn("pdb.enabled=true is not supported", err)

        # 10. Ad-hoc Service exposure (LoadBalancer / NodePort) MUST be rejected by schema
        for bad_svc_type in ("LoadBalancer", "NodePort"):
            err = helm_template(
                f"bad-svc-{bad_svc_type.lower()}",
                {
                    "image": img,
                    "service": {"type": bad_svc_type},
                },
                expect_error=True,
            )
            self.assertTrue("ClusterIP" in err or "type" in err, err)

        # 10b. Explicitly enabling Service with no enabled ports MUST fail cleanly
        err = helm_template(
            "bad-empty-svc",
            {
                "appkitDefaults": False,
                "image": img,
                "service": {"enabled": True},
            },
            expect_error=True,
        )
        self.assertIn("at least one enabled port", err)

        # 11. authorizationPolicy.enabled=true without rules MUST be rejected by schema
        err = helm_template(
            "bad-authz-empty",
            {
                "image": img,
                "authorizationPolicy": {"enabled": True, "rules": []},
            },
            expect_error=True,
        )
        self.assertIn("rules", err)

        # 12. authorizationPolicy with invalid SPIFFE principal MUST be rejected by schema
        err = helm_template(
            "bad-authz-spiffe",
            {
                "image": img,
                "authorizationPolicy": {
                    "enabled": True,
                    "rules": [{"principals": ["invalid-principal"], "ports": [8081]}],
                },
            },
            expect_error=True,
        )
        self.assertIn("principals", err)

        # 13. migration.command MUST be an array of strings (reject string)
        err = helm_template(
            "bad-migration-cmd-str",
            {
                "image": img,
                "migration": {"enabled": True, "command": "/usr/local/bin/migrate"},
            },
            expect_error=True,
        )
        self.assertTrue(
            ("/migration/command" in err or "migration.command" in err) and "array" in err.lower(),
            err,
        )

        # 14. migration.command items MUST be strings (reject non-string element)
        err = helm_template(
            "bad-migration-cmd-item",
            {
                "image": img,
                "migration": {"enabled": True, "command": ["/usr/local/bin/migrate", 42]},
            },
            expect_error=True,
        )
        self.assertTrue(
            ("/migration/command/1" in err or "migration.command.1" in err)
            and "string" in err.lower(),
            err,
        )

        # 15. Unknown field under migration MUST be rejected
        err = helm_template(
            "bad-migration-field",
            {
                "image": img,
                "migration": {"enabled": True, "commmand": ["alembic"]},
            },
            expect_error=True,
        )
        self.assertIn("migration", err)
        self.assertIn("commmand", err)

        # 16. Invalid migration.hook MUST be rejected
        err = helm_template(
            "bad-migration-hook",
            {
                "image": img,
                "migration": {"enabled": True, "hook": "flux"},
            },
            expect_error=True,
        )
        self.assertIn("hook", err)


if __name__ == "__main__":
    unittest.main()
