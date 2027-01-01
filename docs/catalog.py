"""Map stable Wiki page names to their Markdown sources in reading order."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECTIONS = {
    "Users": "User guide",
    "Developers": "Developer guide",
    "Learn": "Learn Istio",
}

TOPICS = {
    "Users": {
        "Users": "docs/users/index.md",
        "Headlamp": "docs/users/headlamp.md",
        "Node-Overview": "headlamp/node-overview/README.md",
        "Traefik": "headlamp/traefik/README.md",
        "Helm-App": "charts/app/README.md",
        "Helm-Extra": "charts/extra/README.md",
        "Audio-Recorder": "vicinae/audio-recorder/README.md",
        "Vicinae": "vicinae/freefall/README.md",
        "Freefall": "docs/users/freefall.md",
        "Freefall-Linux": "skills/freefall/references/linux.md",
        "Freefall-macOS": "skills/freefall/references/macos.md",
        "Freefall-Windows": "skills/freefall/references/windows.md",
        "Freefall-MCP": "skills/freefall/references/mcp.md",
        "BWS-Secrets": "docs/users/bws-secrets.md",
        "BWS-Secrets-Setup": "skills/bws-secrets/references/bitwarden-setup.md",
        "BWS-Secrets-Platforms": "skills/bws-secrets/references/platforms.md",
    },
    "Developers": {
        "Developers": "docs/developers/index.md",
        "Develop-Headlamp": "docs/developers/headlamp.md",
        "Develop-Helm": "docs/developers/helm-extra.md",
        "Develop-Helm-App": "docs/developers/helm-app.md",
        "Develop-Vicinae": "docs/developers/vicinae.md",
        "Develop-Skills": "docs/developers/skills.md",
        "Releases": "RELEASING.md",
        "Wiki": "docs/developers/wiki.md",
    },
    "Learn": {
        "Learn": "docs/learn/index.md",
        "Istio": "notes/istio/README.md",
        **{
            f"Istio-{name[:2]}": f"notes/istio/notes/{name}.md"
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
        "Istio-k3d": "notes/istio/labs/1-istio-k3d/README.md",
    },
}
