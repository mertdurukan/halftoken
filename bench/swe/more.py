#!/usr/bin/env python3
"""Usage: python3 bench/swe/more.py   (needs git, patch and uv)

Draws 100 SWE-bench tasks from six more projects and writes ~/.cache/halftoken/swe-more.json for `stream.mjs --set swe-more.json`.
Each project's issues are shuffled with a fixed seed and taken in that order until its share is full; an issue counts only if its hidden tests
fail before and pass after the real fix on this machine, twice. requests is left out: its tests need a public server.
"""
import concurrent.futures as cf
import glob
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile

from setup import CACHE, clone, issues, retry, run

SEED = 20261227
JOBS = int(os.environ.get("JOBS", "10"))
SHARES = [(("sphinx-doc/sphinx",), 20), (("pytest-dev/pytest",), 20), (("pylint-dev/pylint",), 20), (("pydata/xarray",), 20), (("mwaskom/seaborn", "pallets/flask"), 20)]
SEABORN = "contourpy==1.1.0 cycler==0.11.0 fonttools==4.42.1 importlib-resources==6.0.1 kiwisolver==1.4.5 matplotlib==3.7.2 numpy==1.25.2 packaging==23.1 pillow==10.0.0 pyparsing==3.0.9 pytest==7.4.4 python-dateutil==2.8.2 pytz==2023.3.post1 scipy==1.11.2 six==1.16.0 tzdata==2023.1 zipp==3.16.2 "
OLD_SPHINX = "Jinja2<3.0 sphinxcontrib-applehelp<=1.0.7 sphinxcontrib-devhelp<=1.0.5 sphinxcontrib-qthelp<=1.0.6 sphinxcontrib-htmlhelp<=2.0.4 sphinxcontrib-serializinghtml<=1.1.9 alabaster<0.7.12 markupsafe<=2.0.1"


def number(version):
    return tuple(int(part) for part in version.split("."))


def recipe(repo, version):
    """Python version and packages, after the SWE-bench harness's own definitions."""
    v = number(version)
    if repo == "sphinx-doc/sphinx":
        return "3.9", "[test]", "pytest==7.4.4 roman " + (OLD_SPHINX if v <= (4, 4) else "Jinja2==3.0.3")
    if repo == "pytest-dev/pytest":
        pluggy = "0.11.0" if v == (4, 5) else "1.3.0" if v >= (7, 4) else "0.13.1"
        return "3.9", "", f"attrs==23.1.0 more-itertools==10.1.0 packaging==23.1 pluggy=={pluggy} py==1.11.0 atomicwrites==1.4.1 six==1.16.0 wcwidth==0.2.6 iniconfig==2.0.0 toml==0.10.2 tomli==2.0.1"
    if repo == "pylint-dev/pylint":
        return "3.9", "", "pytest==7.4.4 pytest-benchmark==4.0.0 GitPython==3.1.43 typing-extensions py appdirs platformdirs"
    if repo == "pydata/xarray":
        return "3.10", "", "numpy==1.23.0 packaging==23.1 pandas==1.5.3 pytest==7.4.0 python-dateutil==2.8.2 pytz==2023.3 six==1.16.0 scipy==1.11.1 dask==2022.8.1"
    if repo == "mwaskom/seaborn":
        return "3.9", "", SEABORN + ("pandas==1.3.5" if v < (0, 12) else "pandas==2.0.0")
    old = v == (2, 0)
    return ("3.9" if old else "3.10" if v == (2, 1) else "3.11"), "", "pytest==7.4.4 asgiref blinker itsdangerous==2.1.2 Werkzeug==2.3.7 " + ("Jinja2==3.0.1 click==8.0.1 MarkupSafe==2.1.3" if old else "Jinja2==3.1.2 click==8.1.3 MarkupSafe==2.1.1")


def archive(name, base):
    return retry(lambda: run("git", "archive", base, cwd=f"{CACHE}/{name}", stdout=subprocess.PIPE).stdout)


def environment(key, issue):
    """One environment per project version. Only the project's metadata stays in it: its code must come from the checkout, never from a later commit."""
    name, version = key
    venv = f"{CACHE}/more/{name}-{version}"
    if os.path.exists(f"{venv}/ready"):
        return None
    shutil.rmtree(venv, ignore_errors=True)
    python, extras, packages = recipe(issue["repo"], version)
    folder = tempfile.mkdtemp(prefix="swe-env-")
    try:
        run("tar", "x", "-C", folder, input=archive(name, issue["base_commit"]))
        run("uv", "venv", "-q", "--python", python, venv)
        env = {**os.environ, "SETUPTOOLS_SCM_PRETEND_VERSION": f"{version}.0"}
        done = subprocess.run(["uv", "pip", "install", "-q", "--python", venv, f"{folder}{extras}", "setuptools==68.0.0", *packages.split()], env=env, capture_output=True, text=True)
        if done.returncode:
            return f"{name} {version}: {done.stderr[-600:]}"
        site = glob.glob(f"{venv}/lib/python*/site-packages")[0]
        if name == "pytest":
            shutil.copy(f"{site}/_pytest/_version.py", f"{venv}/_version.py")
        for module in ("_pytest", "pytest", "pytest.py") if name == "pytest" else (name,):
            path = f"{site}/{module}"
            shutil.rmtree(path) if os.path.isdir(path) else os.path.exists(path) and os.remove(path)
        open(f"{venv}/ready", "w").close()
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def passing(task, patch, tar):
    folder = tempfile.mkdtemp(prefix="swe-")
    try:
        run("tar", "x", "-C", folder, input=tar)
        for change in ([patch] if patch else []) + [task["test_patch"]]:
            run("patch", "-p1", "-s", "-f", cwd=folder, input=change, text=True, stdout=subprocess.DEVNULL)
        venv = f"{CACHE}/{task['venv']}"
        for path, source in task["generated"].items():
            shutil.copy(f"{CACHE}/{source}", f"{folder}/{path}")
        env = {**os.environ, "PATH": f"{venv}/bin:{os.environ['PATH']}", "PYTHONPATH": f"{folder}/src:{folder}", "PYTHONWARNINGS": "ignore", "MPLBACKEND": "Agg"}
        done = subprocess.run(["python", "-m", "pytest", "-q", "-rA", "--tb=no", "-p", "no:cacheprovider", "-W", "ignore", *task["tests"]], cwd=folder, env=env, capture_output=True, text=True, timeout=600)
        return set(re.findall(r"^PASSED (\S+)", done.stdout, re.M))
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def check(issue):
    name = issue["repo"].split("/")[1]
    listed = issue["FAIL_TO_PASS"]
    listed = json.loads(listed) if isinstance(listed, str) else listed
    changed = [file for file in re.findall(r"^diff --git a/(\S+)", issue["test_patch"], re.M) if re.search(r"(^|/)(test_[^/]*|[^/]*_test)\.py$", file)]
    tests = sorted({test.split("::")[0] for test in listed} | {file for file in changed if "/roots/" not in file and "/functional/" not in file})
    venv = f"more/{name}-{issue['version']}"
    task = {"id": issue["instance_id"], "repo": name, "venv": venv, "base": issue["base_commit"], "problem": issue["problem_statement"], "test_patch": issue["test_patch"],
            "tests": tests, "generated": {"src/_pytest/_version.py": f"{venv}/_version.py"} if name == "pytest" else {}, "good": False}
    try:
        tar = archive(name, issue["base_commit"])
        before = passing(task, None, tar)
        after = passing(task, issue["patch"], tar) & passing(task, issue["patch"], tar)
    except (subprocess.SubprocessError, OSError) as error:
        return {**task, "why": str(error)[-200:]}
    f2p = after - before
    return {**task, "f2p": sorted(f2p), "p2p": sorted(after & before), "good": bool(f2p & {test.split(" ")[0] for test in listed})}


def main():
    os.makedirs(f"{CACHE}/more", exist_ok=True)
    data = issues()
    pools = []
    for repos, share in SHARES:
        pool = sorted((issue for issue in data.values() if issue["repo"] in repos), key=lambda issue: issue["instance_id"])
        random.Random(SEED).shuffle(pool)
        pools.append((pool, share))
    repos = [repo for group, _ in SHARES for repo in group]
    with cf.ThreadPoolExecutor(JOBS) as pool:
        list(pool.map(lambda repo: clone(f"https://github.com/{repo}.git", repo.split("/")[1]), repos))
        first = {}
        for candidates, _ in pools:
            for issue in candidates:
                first.setdefault((issue["repo"].split("/")[1], issue["version"]), issue)
        for problem in filter(None, pool.map(lambda item: environment(*item), first.items())):
            print("no environment:", problem)
        tasks, left = [], []
        for candidates, share in pools:
            good = []
            for start in range(0, len(candidates), JOBS):
                for task in pool.map(check, candidates[start:start + JOBS]):
                    (good if task["good"] else left).append(task)
                if len(good) >= share:
                    break
            tasks += good[:share]
            print(candidates[0]["repo"], len(good[:share]), "tasks,", sum(task["repo"] in {c["repo"].split("/")[1] for c in candidates} for task in left), "unusable", flush=True)
    for task in left:
        print("left out", task["id"], task.get("why", "no listed test starts to pass"))
    tasks.sort(key=lambda task: (task["repo"], int(task["id"].rsplit("-", 1)[1])))
    with open(f"{CACHE}/swe-more.json", "w") as file:
        json.dump(tasks, file, indent=1)
    print(len(tasks), "tasks")


if __name__ == "__main__":
    sys.exit(main())
