#!/usr/bin/env python3
"""
run_from_url.py - run the whole TD pipeline on ONE branch of a public GitHub repo, given only the URL and
the branch name. WEEKLY snapshots (the commit of each week), like the original pipeline. No Java Driller.

    export SONAR_TOKEN=...            # SonarQube must be UP
    python run_from_url.py https://github.com/square/retrofit --branch trunk
    python run_from_url.py https://github.com/square/retrofit --branch trunk --weeks 52 --end 2019-12-31
    python run_from_url.py https://github.com/square/retrofit --branch trunk --weeks 8 --end 2016-01-31 --limit 3  # test

Snapshots = one commit per week: the last commit of the branch before each week's date, for --weeks weeks
(default 150, like the paper) ending at --end (default: today). Or --since DATE: --weeks weeks counted
forward from that date. A window never runs past the branch's last commit. --weeks 0 = the whole history. A run is resumable: start the same command again after a crash.

  same url+branch asked again   -> the finished result is returned (cached); weeks/end of the first run are kept
  --update                      -> add the weeks since the last run (same weekly grid)
  --force                       -> delete the earlier run and start again
  --limit                       -> TEST ONLY: just the first N weeks; use a separate --out-dir for it

Exit codes: 0 = OK (or cached) | 1 = the pipeline failed | 2 = bad input or setup | 75 = busy
"""
import argparse, csv, datetime as dt, hashlib, json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

# Only public GitHub repos for now. fullmatch (not match) so a trailing newline cannot slip through.
URL_RE = re.compile(r"https://github\.com/([A-Za-z0-9_.-]{1,100})/([A-Za-z0-9_.-]{1,100}?)(?:\.git)?/?")
BRANCH_RE = re.compile(r"[A-Za-z0-9._/-]{1,100}")
CSV_FIELDS = ["name", "enabled", "git_url", "sonar_key", "paper_csv", "weeks", "end", "mvn_args",
              "gradle_args", "build_cmd", "with_tests", "out", "notes", "branch"]
BUSY_TEXT = "another run_repos.py full run is already going"
TABLES = ("project_level.csv", "module_level.csv", "file_level.csv")


class InputError(ValueError):
    """The caller gave something we refuse to run."""


# ---------------------------------------------------------------- input checks
def parse_url(url):
    m = URL_RE.fullmatch((url or "").strip())
    if not m:
        raise InputError("URL must look like https://github.com/<owner>/<repo>")
    owner, repo = m.groups()
    if owner in (".", "..") or repo in (".", ".."):
        raise InputError("URL must look like https://github.com/<owner>/<repo>")
    return owner, repo


def check_branch(branch):
    b = (branch or "").strip()
    if (not BRANCH_RE.fullmatch(b) or b.startswith(("-", "/")) or b.endswith(("/", ".", ".lock"))
            or ".." in b or "//" in b):
        raise InputError("branch name has characters we do not accept (use letters, digits, . _ - /)")
    return b


def slug(s):
    return re.sub(r"[^a-z0-9._-]+", "-", s.lower()).strip("-")


def make_ids(owner, repo, branch):
    """-> (name, sonar_key). One SonarQube project per repo AND branch: SonarQube only accepts analyses
    in date order, so two branches of one repo cannot share a project."""
    bs = slug(branch)
    if bs != branch:            # 'release/1.x' or 'Main' lose information when slugged: add a short hash
        bs = f"{bs}-{hashlib.sha1(branch.encode()).hexdigest()[:6]}"
    o, r = slug(owner), slug(repo)
    return f"{o}_{r}_{bs}", f"{o}:{r}-{bs}"


# ---------------------------------------------------------------- git (list-form calls, never a shell)
def git_env():
    return dict(os.environ, GIT_TERMINAL_PROMPT="0")      # never wait for a password


def check_remote(url, branch, timeout=60):
    """Raise InputError unless the repo is reachable without a login and has this branch."""
    try:
        p = subprocess.run(["git", "ls-remote", "--heads", url, f"refs/heads/{branch}"],
                           capture_output=True, text=True, timeout=timeout, env=git_env())
    except subprocess.TimeoutExpired:
        raise InputError("GitHub did not answer in time")
    if p.returncode != 0:
        raise InputError("repository not found or not public (git said: " + p.stderr.strip()[-200:] + ")")
    if not any(line.split("\t")[-1] == f"refs/heads/{branch}" for line in p.stdout.splitlines()):
        raise InputError(f"branch '{branch}' does not exist in this repository (main? master? trunk?)")


def refresh_clone(clone):
    """An old clone from an earlier request must see new commits and branches."""
    if not os.path.isdir(os.path.join(clone, ".git")):
        return
    try:
        subprocess.run(["git", "-C", clone, "fetch", "origin", "--prune"], capture_output=True,
                       text=True, timeout=900, env=git_env())
    except subprocess.TimeoutExpired:
        print("warning: git fetch timed out - using the clone as it is", file=sys.stderr)


def ensure_clone(url, clone):
    if os.path.isdir(os.path.join(clone, ".git")):
        return
    os.makedirs(os.path.dirname(clone), exist_ok=True)
    p = subprocess.run(["git", "clone", "--quiet", "--", url, clone], capture_output=True, text=True,
                       env=git_env())
    if p.returncode != 0:
        raise InputError("git clone failed: " + p.stderr.strip()[-200:])


def _git_dates(clone, branch, *args):
    p = subprocess.run(["git", "-C", clone, "log", "--first-parent", "--format=%cs", *args, "origin/" + branch],
                       capture_output=True, text=True)
    lines = p.stdout.split()
    if p.returncode or not lines:
        raise InputError(f"cannot read the commits of branch {branch}")
    return [dt.date.fromisoformat(x) for x in lines]


def plan_window(clone, branch, weeks, end, old=None, update=False, since=None, today=None):
    """-> (weeks, end) of the weekly grid (labels = end, end-7, end-14 ...).
    A started run keeps its grid (labels never change); --update only appends whole weeks to it.
    New run:
      since given -> `weeks` weeks counted forward from it (end is ignored)
      else        -> `weeks` weeks ending at `end` (default: today)
    A DEFAULT end or a window that runs past the branch's last commit is cut at that commit: later weeks
    would only repeat it. weeks = 0 means the whole history (first commit, or `since`, to the end)."""
    dates = _git_dates(clone, branch)
    last, first = dates[0], dates[-1]
    if old:
        w0, e0 = old["weeks"], dt.date.fromisoformat(old["end"])
        if not update:
            return w0, e0
        k = max(0, -(-(last - e0).days // 7))
        return w0 + k, e0 + dt.timedelta(weeks=k)
    if since:
        s = dt.date.fromisoformat(since)
        if s > last:
            raise InputError(f"--since {since} is after the last commit of {branch} ({last})")
        e = min(s + dt.timedelta(weeks=weeks - 1), last) if weeks else last
        n = (e - s).days // 7 + 1
        return n, s + dt.timedelta(weeks=n - 1)
    e = dt.date.fromisoformat(end) if end else min(today or dt.date.today(), last)
    return (weeks if weeks else max(1, (e - first).days // 7 + 1)), e


# ---------------------------------------------------------------- run_repos bookkeeping
def load_status(path):
    if not os.path.exists(path):
        return {}
    with open(path, newline="") as f:
        return {r["name"]: r for r in csv.DictReader(f)}


def now():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def build_result(name, url, branch, out, repo_marts, st, **extra):
    status = extra.get("status") or st.get("status") or "ERROR"
    mart = os.path.join(repo_marts, name + ".zip")
    csv_path = os.path.join(repo_marts, name, "mart_all_levels.csv")
    ok = status == "OK"            # results of a failed or unfinished run are never handed out
    res = {"name": name, "url": url, "branch": branch, "snapshots": "weekly",
           "status": status, "message": st.get("message", ""),
           "snapshots_ok": st.get("weeks_ok", ""), "snapshots_planned": st.get("weeks_planned", ""),
           "run_folder": out,
           "mart_zip": mart if ok and os.path.exists(mart) else None,
           "mart_csv": csv_path if ok and os.path.exists(csv_path) else None,
           "tables": {t: os.path.join(out, t) for t in TABLES
                      if ok and os.path.exists(os.path.join(out, t))},
           "cached": False}
    res.update(extra)
    return res


def is_busy(out_dir):
    """True when another full run_repos.py run holds its lock (same lock file as run_repos.py).
    Checked BEFORE we delete anything, so a busy server never costs us an earlier good result."""
    try:
        import fcntl
    except ImportError:                      # not Linux: run_repos.py itself cannot run there
        return False
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, ".run_repos.lock"), "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return True
        fcntl.flock(f, fcntl.LOCK_UN)
    return False


def emit(res, out=None):
    text = json.dumps(res, indent=2)
    print(text)
    if out and os.path.isdir(out):
        with open(os.path.join(out, "result.json"), "w") as f:
            f.write(text + "\n")


def run_streaming(cmd):
    """Run a command, show its output live, return (exit code, last lines)."""
    tail = []
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1) as p:
        for line in p.stdout:
            print(line, end="", flush=True)
            tail.append(line)
            tail = tail[-200:]
    return p.returncode, "".join(tail)


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", help="https://github.com/<owner>/<repo>")
    ap.add_argument("--branch", required=True, help="branch to analyse (main, master, trunk, ...)")
    ap.add_argument("--origin-sha", help="End the weekly plan at this exact source revision")
    ap.add_argument("--update", action="store_true", help="add the weeks since the last run")
    ap.add_argument("--force", action="store_true", help="delete the earlier run and start again")
    ap.add_argument("--weeks", type=int, default=150, help="number of weekly snapshots (0 = whole history)")
    ap.add_argument("--end", default=None, help="last week YYYY-MM-DD (default: today, or the branch's last commit if older)")
    ap.add_argument("--since", default=None, help="first week YYYY-MM-DD: --weeks weeks counted FORWARD from it (--end is ignored)")
    ap.add_argument("--limit", type=int, default=0, help="TEST ONLY: just the first N weeks")
    ap.add_argument("--min-built-share", type=float, default=0.3,
                    help="share of commits that must build for status OK (old commits often cannot; default 0.3)")
    ap.add_argument("--min-free-gb", type=float, default=15,
                    help="stop before running when less free disk space remains than this (default: 15 GB)")
    ap.add_argument("--give-up-after", type=int, default=25,
                    help="give up when the first N build attempts all fail (default 25)")
    ap.add_argument("--work", default="~/td-work", help="where the git clones live")
    ap.add_argument("--out-dir", default="~/td-out", help="run folders and repos_status.csv")
    ap.add_argument("--zenodo", default="~/zenodo")
    ap.add_argument("--repo-marts", default="~/td-marts", help="one mart per repo is written here")
    ap.add_argument("--sonar", default=os.environ.get("SONAR_URL", "http://localhost:9000"))
    ap.add_argument("--dry-run", action="store_true", help="show what would run; touch nothing")
    a = ap.parse_args(argv)
    work, out_dir, zenodo, repo_marts = (os.path.abspath(os.path.expanduser(p)) for p in
                                         (a.work, a.out_dir, a.zenodo, a.repo_marts))

    # 1. input checks
    try:
        owner, repo = parse_url(a.url)
        branch = check_branch(a.branch)
        if a.origin_sha and (not re.fullmatch(r"[0-9a-f]{40}", a.origin_sha) or not a.end or a.since or a.update):
            raise InputError("--origin-sha requires a full lowercase Git SHA and an explicit --end")
        if a.limit < 0:
            raise InputError("--limit must be 0 or more")
        if a.weeks < 0:
            raise InputError("--weeks must be 0 or more")
        if a.since:
            dt.date.fromisoformat(a.since)
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.since):
                raise InputError("--since must look like YYYY-MM-DD")
            a.end = None                      # since wins: the window starts at `since`
        if a.end:
            dt.date.fromisoformat(a.end)
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.end):
                raise InputError("--end must look like YYYY-MM-DD")
        if not 0 <= a.min_built_share <= 1:
            raise InputError("--min-built-share must be between 0 and 1")
        if a.force and a.update:
            raise InputError("use --force or --update, not both")
    except (InputError, ValueError) as e:
        print(json.dumps({"status": "BAD_INPUT", "message": str(e)}, indent=2))
        return 2
    git_url = f"https://github.com/{owner}/{repo}.git"
    name, key = make_ids(owner, repo, branch)
    if a.origin_sha:
        # The cached scan and Sonar project must identify the pinned revision.
        run_scope = hashlib.sha256(out_dir.encode()).hexdigest()[:12]
        name, key = f"{name}_{a.origin_sha}", f"{key}:{a.origin_sha}:{run_scope}"
    out = os.path.join(out_dir, f"{name}_final")
    clone = os.path.join(work, key.replace(":", "_").replace("/", "_"))   # same rule as run_repos.py
    status_file = os.path.join(out_dir, "repos_status.csv")
    extra = ["--limit", str(a.limit)] if a.limit else []
    if a.origin_sha:
        extra += ["--origin-sha", a.origin_sha]
    cmd = [sys.executable, os.path.join(HERE, "run_repos.py"), "<one-row csv>", "--only", name, "--redo",
           "--no-mart", "--work", work, "--out-dir", out_dir, "--zenodo", zenodo,
           "--repo-marts", repo_marts, "--sonar", a.sonar, "--min-weeks-share", str(a.min_built_share),
           "--give-up-after", str(a.give_up_after), "--min-free-gb", str(a.min_free_gb)]
    if extra:
        cmd.append("--pipeline-args=" + " ".join(extra))     # one token: the value itself starts with "--"

    if a.dry_run:
        print(f"name       : {name}\nsonar key  : {key}\nbranch     : {branch}\nsnapshots  : weekly, "
              f"{a.weeks or 'all'} weeks "
              f"{'starting ' + a.since if a.since else 'ending ' + (a.end or 'today (or the last commit if older)')}"
              f"{' (test: ' + ' '.join(extra) + ')' if extra else ''}\nclone      : {clone}"
              f"\nrun folder : {out}\ncommand    : {' '.join(cmd)}\n(dry run: nothing was run)")
        return 0

    if not os.environ.get("SONAR_TOKEN"):
        print(json.dumps({"status": "BAD_SETUP", "message": "set SONAR_TOKEN first"}, indent=2))
        return 2

    # 2. same request already done? -> return it
    old = load_status(status_file).get(name, {})
    if old.get("status") == "OK" and os.path.isdir(out) and not (a.force or a.update):
        emit(build_result(name, git_url, branch, out, repo_marts, old, cached=True), out)
        return 0

    # 3. is the pipeline free? does the repo / branch exist? (before anything is deleted)
    if is_busy(out_dir):
        emit(build_result(name, git_url, branch, out, repo_marts, {},
                          status="BUSY", message="another full run is going - try again later"))
        return 75
    try:
        check_remote(git_url, branch)
    except InputError as e:
        print(json.dumps({"status": "BAD_INPUT", "message": str(e)}, indent=2))
        return 2

    # 4. only --force starts over. Otherwise an earlier run folder is RESUMED (that is what makes a
    #    multi-day run survive a crash) and --update adds the new commits to it.
    os.makedirs(out_dir, exist_ok=True)
    if a.force and os.path.isdir(out):
        if not (os.path.abspath(out).startswith(out_dir + os.sep) and out.endswith("_final")):
            print(json.dumps({"status": "BAD_SETUP", "message": f"refusing to delete {out}"}, indent=2))
            return 2
        shutil.rmtree(out)
    refresh_clone(clone)
    pp = os.path.join(out, "run_params.json")
    old_p = None
    if not a.force and os.path.exists(pp):
        with open(pp) as f:
            old_p = json.load(f)
    try:
        ensure_clone(git_url, clone)
        weeks_n, end_d = plan_window(clone, branch, a.weeks, a.end, old_p, a.update, a.since)
    except InputError as e:
        print(json.dumps({"status": "BAD_INPUT", "message": str(e)}, indent=2))
        return 2
    if a.update and old_p and (weeks_n, end_d.isoformat()) == (old_p["weeks"], old_p["end"]) \
            and old.get("status") == "OK":
        emit(build_result(name, git_url, branch, out, repo_marts, old, cached=True), out)     # nothing new
        return 0
    os.makedirs(out, exist_ok=True)
    with open(pp, "w") as f:
        json.dump({"weeks": weeks_n, "end": end_d.isoformat()}, f)

    # 5. one-row repos CSV, then the existing pipeline does everything
    row = {"name": name, "enabled": "1", "git_url": git_url, "sonar_key": key, "with_tests": "0",
           "branch": branch, "weeks": str(weeks_n), "end": end_d.isoformat(), "notes": "created by run_from_url.py"}
    tmp = tempfile.NamedTemporaryFile("w", suffix=".csv", dir=out_dir, delete=False, newline="")
    try:
        w = csv.DictWriter(tmp, fieldnames=CSV_FIELDS)
        w.writeheader()
        w.writerow({k: row.get(k, "") for k in CSV_FIELDS})
        tmp.close()
        cmd[2] = tmp.name
        started = now()
        rc, tail = run_streaming(cmd)
    finally:
        tmp.close()
        os.unlink(tmp.name)

    # 6. read the outcome
    st = load_status(status_file).get(name, {})
    if BUSY_TEXT in tail:
        res = build_result(name, git_url, branch, out, repo_marts, {},
                           status="BUSY", message="another full run is going - try again later")
        code = 75
    else:
        if not st or st.get("finished", "") < started:        # run_repos died before writing a status
            st = {"status": "ERROR", "message": f"run_repos.py exited with {rc} before writing a status; "
                                                f"see {out}/run_repos.log"}
        res = build_result(name, git_url, branch, out, repo_marts, st, weeks=weeks_n, end=end_d.isoformat())
        code = 0 if res["status"] == "OK" else 1
    emit(res, out)
    return code


if __name__ == "__main__":
    sys.exit(main())
