#!/usr/bin/env bash
# Builds a synthetic, invented workspace under the folder given as $1. No network, deterministic.
set -euo pipefail
root="${1:?usage: fixture.sh <empty root folder>}"
[ -d "$root" ] || { echo "not a folder: $root" >&2; exit 2; }
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
exec python3 -I - "$root" <<'PY'
import json, os, subprocess, sys
from pathlib import Path

root = Path(sys.argv[1])
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
       "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
       "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid"}

GH = "https://github.com/"
ADO = "https://quillcorp@dev.azure.com/quillcorp/harbor/_git/"
GL = "https://gitlab.example.net/orbit-team/"
BB = "https://bitbucket.org/driftwood-co/"


def w(p, text):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def csproj(sdk="Microsoft.NET.Sdk", exe=False, test=False, extra=""):
    pk = ""
    if test:
        pk = '<PackageReference Include="Microsoft.NET.Test.Sdk" Version="17.0.0" /><PackageReference Include="xunit" Version="2.6.0" />'
    out = "<OutputType>Exe</OutputType>" if exe else ""
    return f'<Project Sdk="{sdk}"><PropertyGroup><TargetFramework>net8.0</TargetFramework>{out}</PropertyGroup><ItemGroup>{pk}{extra}</ItemGroup></Project>\n'


def comp(repo, kind, path, name=None):
    d = repo / path
    n = name or Path(path).name or repo.name
    if kind == "web":
        w(d / f"{n}.csproj", csproj("Microsoft.NET.Sdk.Web")); w(d / "Program.cs", "// entry\n")
    elif kind == "lib":
        w(d / f"{n}.csproj", csproj())
    elif kind == "exe":
        w(d / f"{n}.csproj", csproj(exe=True)); w(d / "Program.cs", "// entry\n")
    elif kind == "test":
        w(d / f"{n}.csproj", csproj(test=True))
    elif kind == "react":
        w(d / "package.json", json.dumps({"name": n, "dependencies": {"react": "18.0.0"}, "scripts": {"dev": "vite"}}))
    elif kind == "next":
        w(d / "package.json", json.dumps({"name": n, "dependencies": {"next": "14.0.0", "react": "18.0.0"}, "scripts": {"dev": "next dev"}}))
        w(d / "tsconfig.json", "{}")
    elif kind == "express":
        w(d / "package.json", json.dumps({"name": n, "dependencies": {"express": "4.0.0"}, "scripts": {"start": "node index.js"}}))
    elif kind == "npmlib":
        w(d / "package.json", json.dumps({"name": n, "main": "index.js"}))
    elif kind == "npmcli":
        w(d / "package.json", json.dumps({"name": n, "bin": {n: "cli.js"}}))
    elif kind == "pyapi":
        w(d / "pyproject.toml", f'[project]\nname = "{n}"\ndependencies = ["fastapi>=0.100"]\n')
    elif kind == "pycli":
        w(d / "pyproject.toml", f'[project]\nname = "{n}"\ndependencies = []\n[project.scripts]\n{n} = "{n}:main"\n')
    elif kind == "pylib":
        w(d / "pyproject.toml", f'[project]\nname = "{n}"\ndependencies = ["numpy"]\n')
    elif kind == "goapi":
        w(d / "go.mod", f"module example.invalid/{n}\n\nrequire github.com/gin-gonic/gin v1.9.0\n"); w(d / "main.go", "package main\n")
    elif kind == "golib":
        w(d / "go.mod", f"module example.invalid/{n}\n\ngo 1.22\n")
    elif kind == "rustapi":
        w(d / "Cargo.toml", f'[package]\nname = "{n}"\n[dependencies]\naxum = "0.7"\n'); w(d / "src/main.rs", "fn main() {}\n")
    elif kind == "rustlib":
        w(d / "Cargo.toml", f'[package]\nname = "{n}"\n'); w(d / "src/lib.rs", "")
    elif kind == "java":
        w(d / "pom.xml", "<project><artifactId>sdk</artifactId></project>\n")
    elif kind == "kotlin":
        w(d / "build.gradle.kts", "plugins { kotlin(\"android\") }\n")
    elif kind == "docker":
        w(d / "Dockerfile", "FROM scratch\n")
    elif kind == "tf":
        w(d / "main.tf", "# infra\n")
    else:
        raise SystemExit("bad kind " + kind)


def make(path, remote, purpose, comps, date, dne=False, files=None, hint_system=None):
    repo = root / path
    repo.mkdir(parents=True)
    run = lambda *a: subprocess.run(["git", "-C", str(repo), *a], env=ENV, check=True, capture_output=True)
    run("init", "-q", "-b", "main")
    if remote:
        run("remote", "add", "origin", remote)
    if purpose:
        w(repo / "README.md", f"# {Path(path).name}\n\n{purpose}\n\nMore detail lives in the wiki.\n")
    for kind, p in comps:
        comp(repo, kind, p)
    for f, t in (files or {}).items():
        w(repo / f, t)
    if dne:
        w(repo / ".workspace-map.toml", "do_not_edit = true\n")
    run("add", "-A")
    env = {**ENV, "GIT_AUTHOR_DATE": f"{date}T12:00:00+00:00", "GIT_COMMITTER_DATE": f"{date}T12:00:00+00:00"}
    subprocess.run(["git", "-C", str(repo), "-c", "commit.gpgsign=false", "commit", "-q", "-m", "init", "--allow-empty"],
                   env=env, check=True, capture_output=True)


# northwind-labs
tb = "Double-entry bookkeeping service for small shops."
tbc = [("web", "src/Tallybook.Api"), ("lib", "src/Tallybook.Core"), ("test", "tests/Tallybook.Tests")]
make("tallybook", GH + "northwind-labs/tallybook", tb, tbc, "2026-06-10")
make("old-ledger-clone", GH + "northwind-labs/tallybook", tb, tbc, "2026-04-02")
make("parcel-tracker", GH + "northwind-labs/parcel-tracker", "Tracks courier parcels across carriers and sends delivery alerts.",
     [("exe", "src/Parcel.Worker"), ("react", "web")], "2026-05-03")
make("glowmeter", GH + "northwind-labs/glowmeter", "Command-line tool that reports the energy use of home sensors.",
     [("pycli", ".")], "2026-02-11")
make("beacon-docs", GH + "northwind-labs/beacon-docs", "Static documentation site for the Beacon design system.",
     [("react", ".")], "2026-03-19")
make("kiln-runner", GH + "northwind-labs/kiln-runner", "Job runner that schedules batch ceramics-oven simulations.",
     [("goapi", ".")], "2026-01-27")
make("tidepool-infra", GH + "northwind-labs/tidepool-infra", "Terraform modules for the Tidepool staging environment.",
     [("tf", "modules/network"), ("tf", "modules/database")], "2026-04-21")
make("northwind-handbook", GH + "northwind-labs/northwind-handbook", None,
     [("npmlib", "tools/lintdocs")], "2026-02-02", files={"docs/onboarding.md": "# Onboarding checklist\n"})
make("quartz-notify", GH + "northwind-labs/quartz-notify", "Sends email and push notifications for the Quartz platform.",
     [("express", "."), ("docker", ".")], "2026-05-28")
make("shared-templates", GH + "northwind-labs/skillshare", "Shared checklist templates for onboarding new engineers.",
     [], "2026-05-15")
make("shared-templates-live", GH + "northwind-labs/skillshare", "Shared checklist templates for onboarding new engineers.",
     [], "2026-05-15", dne=True)
pf = "Batch image resizer with a plugin API for filters."
pfc = [("exe", "src/Forge.Cli"), ("lib", "src/Forge.Filters")]
make("forge-main", GH + "northwind-labs/pixel-forge", pf, pfc, "2026-03-30")
make("forge-spare", GH + "northwind-labs/pixel-forge", pf, pfc, "2026-07-09")
make("forge-trial", GH + "northwind-labs/pixel-forge", pf, pfc, "2026-05-01")

# zephyr-works
make("ember-gateway", GH + "zephyr-works/ember-gateway", "API gateway that rate-limits and authenticates partner traffic.",
     [("web", "src/Ember.Gateway"), ("test", "tests/Ember.Gateway.Tests")], "2026-06-02")
make("ember-admin", GH + "zephyr-works/ember-admin", "Admin console for managing Ember gateway partners.",
     [("next", ".")], "2026-06-05")
make("cobalt-ml", GH + "zephyr-works/cobalt-ml", "Trains and serves demand forecasting models for warehouses.",
     [("pyapi", "serving"), ("pylib", "training")], "2026-04-14")
make("cobalt-notebooks", GH + "zephyr-works/cobalt-notebooks", None, [("pylib", ".")], "2026-01-09")
make("zephyr-sdk-js", GH + "zephyr-works/zephyr-sdk-js", "JavaScript client library for the Zephyr public API.",
     [("npmlib", ".")], "2026-03-08")
make("mothership", GH + "zephyr-works/mothership", "Monorepo for the Mothership fleet dashboard and its agents.",
     [("react", "apps/dashboard"), ("npmcli", "packages/fleet-agent"), ("goapi", "services/ingest")], "2026-06-20",
     files={"pnpm-workspace.yaml": "packages:\n  - apps/*\n"})
make("sundial-cron", GH + "zephyr-works/sundial-cron", "Cron expression parser and scheduler for .NET.",
     [("lib", "src/Sundial.Cron"), ("test", "tests/Sundial.Cron.Tests")], "2026-02-25")
make("lantern-ci", GH + "zephyr-works/lantern-ci", "Reusable CI pipeline templates and build agent images.",
     [("docker", "agent-image")], "2026-05-09")
make("vellum-pdf", GH + "zephyr-works/vellum-pdf", "Renders invoices and reports to PDF from HTML templates.",
     [("lib", "src/Vellum.Pdf")], "2026-03-02")

# Azure DevOps system quillcorp/harbor
make("harbor-api", ADO + "harbor-api", "Shipping manifest service for the Harbor platform.",
     [("web", "src/Harbor.Api"), ("lib", "src/Harbor.Domain"), ("lib", "src/Harbor.Infrastructure")], "2026-06-18")
make("hotfix-checkout", ADO + "harbor-api", "Shipping manifest service for the Harbor platform.",
     [("web", "src/Harbor.Api"), ("lib", "src/Harbor.Domain"), ("lib", "src/Harbor.Infrastructure")], "2026-03-07")
make("harbor-web", ADO + "harbor-web", "Customer portal for tracking shipments, built with Next.js.", [("next", ".")], "2026-06-11")
make("harbor-landing", ADO + "harbor-landing", "Public marketing and content site for the Harbor brand.", [("next", ".")], "2026-05-22")
make("harbor-billing", ADO + "harbor-billing", "Invoices customers and reconciles carrier payments.",
     [("web", "src/Harbor.Billing.Api"), ("lib", "src/Harbor.Billing.Domain")], "2026-06-01")
make("harbor-pipelines", ADO + "harbor-pipelines", None, [("tf", "infra"), ("docker", "build-agent")], "2026-02-17")

# gitlab orbit-team
make("orbit-core", GL + "orbit-core.git", "Flight-path planning library for satellite constellations.", [("rustlib", ".")], "2026-04-03")
make("orbit-viewer", GL + "orbit-viewer.git", "Desktop viewer for orbit simulations.", [("react", ".")], "2026-04-30")
make("telemetry-sink", GL + "telemetry-sink.git", "Collects satellite telemetry packets into a time-series store.", [("rustapi", ".")], "2026-05-19")
make("sink-backup", GL + "telemetry-sink.git", "Collects satellite telemetry packets into a time-series store.", [("rustapi", ".")], "2026-02-06")
make("groundstation-ops", GL + "groundstation-ops.git", "Runbooks and scripts for ground station operators.", [],
     "2026-01-15", files={"docs/runbook.md": "# Antenna failover runbook\n"})
make("orbit-terraform", GL + "orbit-terraform.git", "Infrastructure for the orbit team staging cluster.", [("tf", ".")], "2026-03-12")
make("launch-calendar", GL + "launch-calendar.git", "Calendar of planned launches with email reminders.",
     [("pyapi", "."), ("docker", ".")], "2026-05-05")
make("comet-cli", GL + "comet-cli.git", None, [("pycli", ".")], "2026-02-28")
make("orbit-sdk-java", GL + "orbit-sdk-java.git", "Java client for the orbit data API.", [("java", ".")], "2026-03-25")

# mossbank-dev
make("fernwood-recipes", GH + "mossbank-dev/fernwood-recipes", "Recipe sharing web app with ingredient scaling.",
     [("react", "client"), ("express", "server")], "2026-05-30")
make("mossbank-budget", GH + "mossbank-dev/mossbank-budget", "Personal budgeting app with envelope accounting.",
     [("exe", "src/Budget.Desktop")], "2026-04-08")
make("mossy-bot", GH + "mossbank-dev/mossy-bot", "Chat bot that posts standup reminders to team channels.", [("pycli", ".")], "2026-06-14")
make("peatlands", GH + "mossbank-dev/peatlands", None, [("golib", ".")], "2026-01-20")
make("lichen-ui", GH + "mossbank-dev/lichen-ui", "Component library of accessible form controls.", [("npmlib", ".")], "2026-05-12")
make("sphagnum-etl", GH + "mossbank-dev/sphagnum-etl", "Nightly ETL jobs that load open weather data into Postgres.",
     [("pylib", "."), ("docker", ".")], "2026-03-16")

# bitbucket driftwood-co
make("drift-compass", BB + "drift-compass.git", "Hiking route planner with offline maps.", [("react", "web")], "2026-04-25")
make("drift-api", BB + "drift-api.git", "REST API for trail and elevation data.", [("web", "src/Drift.Api")], "2026-04-26")
make("drift-tiles", BB + "drift-tiles.git", "Generates map tiles from open elevation data.", [("pycli", ".")], "2026-02-20")
make("drift-android", BB + "drift-android.git", None, [("kotlin", "app")], "2026-03-04")

# local-only, nested
make("experiments/qr-spike", None, "Spike for comparing QR code libraries.", [("exe", "QrSpike")], "2026-06-25")
make("scratch-pad", None, "Throwaway notes and snippets.", [], "2026-06-26")
PY
