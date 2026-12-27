"""Score the active project's basic hygiene. Checks presence, not quality."""
from __future__ import annotations

import re
from pathlib import PurePosixPath

from app.actions import result
from app.locale import current_language
from . import skill
from ._git import git

# key: (points, pt label, en label, pt tip, en tip)
CHECKS = {
    "readme": (15, "README", "README", "Criar um README com instalação e uso", "Write a README with install and usage"),
    "license": (10, "Licença", "License", "Adicionar um arquivo LICENSE", "Add a LICENSE file"),
    "ignore": (10, ".gitignore", ".gitignore", "Criar um .gitignore", "Create a .gitignore"),
    "tests": (20, "Testes", "Tests", "Adicionar testes automatizados", "Add automated tests"),
    "ci": (15, "CI", "CI", "Configurar um workflow de CI para rodar os testes", "Set up a CI workflow that runs tests"),
    "lock": (10, "Dependências travadas", "Locked dependencies", "Versionar o lockfile das dependências", "Commit the dependency lockfile"),
    "env": (10, "Sem .env no Git", "No .env in Git", "Remover o .env do Git e trocar as chaves", "Untrack .env and rotate its keys"),
    "clean": (5, "Tudo commitado", "Everything committed", "Fazer commit das mudanças pendentes", "Commit pending changes"),
    "active": (5, "Commit nos últimos 30 dias", "Commit in the last 30 days", "Retomar o projeto com um commit", "Get back to the project with a commit"),
}
LOCKS = {"pyproject.toml": {"uv.lock", "poetry.lock", "pdm.lock"}, "package.json": {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock"},
         "go.mod": {"go.sum"}, "cargo.toml": {"cargo.lock"}}


@skill("health")
def health(query: str, engine) -> dict:
    pt = current_language() == "pt"
    repo = engine.projects.active_path()
    paths = [PurePosixPath(p.casefold()) for p in git(repo, "ls-files", "-z").split("\0") if p]
    root = {p.name for p in paths if len(p.parts) == 1}
    names = {p.name for p in paths}
    manifests = [name for name in LOCKS if name in root]
    passed = {
        "readme": any(n.startswith("readme") for n in root),
        "license": any(n.startswith(("license", "licence", "copying")) for n in root),
        "ignore": ".gitignore" in root,
        "tests": any(re.search(r"(^test_.+\.py$|_test\.(py|go)$|\.(test|spec)\.[jt]sx?$)", p.name)
                     or set(p.parts[:-1]) & {"test", "tests", "__tests__"} for p in paths),
        "ci": any(p.parts[:2] == (".github", "workflows") for p in paths) or ".gitlab-ci.yml" in root,
        "lock": all(LOCKS[m] & root for m in manifests) if manifests else "requirements.txt" in root,
        "env": not any(n == ".env" or (n.startswith(".env.") and not n.endswith((".example", ".sample"))) for n in names),
        "clean": not git(repo, "status", "--porcelain").strip(),
        "active": bool(git(repo, "log", "-1", "--since=30.days", "--format=%h").strip()) if paths else False,
    }
    checks = [{"label": c[1] if pt else c[2], "points": c[0], "ok": bool(passed[key]), "tip": c[3] if pt else c[4]}
              for key, c in CHECKS.items()]
    score = sum(c["points"] for c in checks if c["ok"])
    message = f"{'Saúde de' if pt else 'Health of'} {repo.name}: {score}/100"
    return result(message, panel={"type": "health", "score": score, "checks": checks}, state="thinking")
