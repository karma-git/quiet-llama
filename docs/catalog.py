"""Only these Markdown sources are published, in reading order."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGS = ("en", "ru")
SECTIONS = {
    "Users": ("User guide", "Пользователям"),
    "Developers": ("Developer guide", "Разработчикам"),
    "Learn": ("Learn Istio", "Изучаем Istio"),
}


def pair(section, name, *, en=None, ru=None):
    """Use a component's existing guide whenever it is the canonical source."""
    return (
        en or f"docs/en/{section}/{name}.md",
        ru or f"docs/ru/{section}/{name}.md",
    )


TOPICS = {
    "Users": {
        "Users": pair("users", "index"),
        "Headlamp": pair("users", "headlamp"),
        "Node-Overview": pair("users", "node-overview", en="headlamp/node-overview/README.md"),
        "Traefik": pair("users", "traefik", en="headlamp/traefik/README.md"),
        "Helm-Extra": pair("users", "helm-extra", ru="charts/extra/README.md"),
        "Vicinae": pair("users", "vicinae", en="vicinae/freefall/README.md"),
        "Freefall": pair("users", "freefall"),
        **{
            f"Freefall-{label}": pair(
                "users", platform, en=f"skills/freefall/references/{platform}.md"
            )
            for platform, label in [
                ("linux", "Linux"),
                ("macos", "macOS"),
                ("windows", "Windows"),
                ("mcp", "MCP"),
            ]
        },
    },
    "Developers": {
        "Developers": pair("developers", "index"),
        "Develop-Headlamp": pair("developers", "headlamp"),
        "Develop-Helm": pair("developers", "helm-extra"),
        "Develop-Vicinae": pair("developers", "vicinae"),
        "Develop-Skills": pair("developers", "skills"),
        "Releases": pair("developers", "releases", ru="RELEASING.md"),
        "Wiki": pair("developers", "wiki"),
    },
    "Learn": {
        "Learn": pair("learn", "index"),
        "Istio": pair("learn", "istio", ru="notes/istio/README.md"),
        **{
            f"Istio-{name[:2]}": pair("learn", name, ru=f"notes/istio/notes/{name}.md")
            for name in (
                "01-course-introduction",
                "02-introduction-to-istio-service-mesh",
                "03-installing-and-configuring-istio-service-mesh",
                "04-managing-ingress-and-egress-traffic",
                "05-managing-traffic-with-istio",
                "06-resiliency-and-fault-injection",
                "07-observability-in-istio",
                "08-security",
                "09-ambient-mode",
                "10-advanced-topics",
                "11-troubleshooting",
            )
        },
        "Istio-k3d": pair("learn", "k3d", ru="notes/istio/labs/1-istio-k3d/README.md"),
    },
}
