"""Record your half of the scenario video in one terminal: press Enter, one scenario at a time.

    python scripts/with_env.py -m scripts.record_video --person claudea     # chapters 1-14
    python scripts/with_env.py -m scripts.record_video --person myron       # chapters 15-32 and make test
    python -m scripts.record_video --person claudea --practice              # free rehearsal, never evidence

For each scenario it prints the chapter's title and what the agent should do, shows the test task
(Enter), runs it with the command docs/recording.md gives (Enter), prints the check's result and run
ID, and then shows the real app's pages for that take, one per Enter, in one browser window: its run
trace, its request, its thread, the queue and approvals, served look-only from the take's own sandbox on
port 8001. Where a judge decides the case, Enter runs it and
the page fills in its verdict. Chapters 20 and 28-32 and the last chapter run their tests the same way.

Each take is a new arm (video-NN-...-01, -02 for a retake); nothing is overwritten. Every result is
added to results/video-takes-<person>.md, for the README's chapter table.

Options: --start-at N skips to chapter N (to resume), --only N records just chapter N (repeatable),
--browser chrome|brave|safari picks the browser (it opens one window on the right half and
reuses it), --no-browser prints the page link without opening it, --practice uses a free fake model.
"""
from __future__ import annotations

import argparse
import os
import shlex
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
import webbrowser
from urllib.parse import quote
from pathlib import Path

from app import recording
from harness import ROOT, records

PEOPLE = {"claudea": range(1, 15), "myron": range(15, 33)}
PORT = recording.VIEWER_PORT
BOLD, DIM, RED, GREEN, CYAN, RESET = "\033[1m", "\033[2m", "\033[31m", "\033[32m", "\033[36m", "\033[0m"


def plan(person: str, start_at: int = 1, only: list[int] | None = None) -> list[dict]:
    """The person's steps, in chapter order: each launch case, each test chapter, then the suite."""
    chapters = PEOPLE[person]
    steps = []
    by_chapter: dict[int, list] = {}
    for entry in recording.cases():
        by_chapter.setdefault(entry["scenario"], []).append(entry)
    order = {"detail": 0, "changed": 1, "none": 0, "multiple": 1}   # the handout's 3a/3b and 11a/11b order
    for n in chapters:
        if n < start_at or (only and n not in only):
            continue
        variants = sorted(by_chapter.get(n, []), key=lambda e: order.get(e["variant"], 5))
        for i, entry in enumerate(variants, 1):
            steps.append({"kind": "take", "chapter": n, "case": entry, "part": (i, len(variants))})
        if n in recording.TESTS:
            steps.append({"kind": "test", "chapter": n, "key": n})
    if person == "myron" and not only:
        steps += [{"kind": "test", "chapter": None, "key": "suite"}, {"kind": "test", "chapter": None, "key": "check"}]
    return steps


# -- the screen ------------------------------------------------------------------------------------

def say(text: str = "") -> None:
    print(text, flush=True)


def pause(prompt: str, choices: str = "") -> str:
    """Wait for Enter (or one of `choices`, such as r for a retake or q to quit)."""
    hint = "  ".join(f"[{c}] {w}" for c, w in (("r", "retake"), ("s", "skip"), ("q", "quit")) if c in choices)
    try:
        answer = input(f"\n{CYAN}▶ Press Enter to {prompt}{RESET}{'   ' + DIM + hint + RESET if hint else ''} ").strip().lower()
    except EOFError:
        answer = ""
    if answer == "q":
        raise KeyboardInterrupt
    return answer


def chapter_title(step: dict) -> tuple[str, str, str, str]:
    """(title, kind, what the agent should do, part) for a step."""
    if step["chapter"] is None:
        title = "The last chapter: the whole test suite" if step["key"] == "suite" else "The last chapter: structure checks"
        return title, "", "Every test passes." if step["key"] == "suite" else "All four structure checks pass.", ""
    name, kind, should = recording.SCENARIOS[step["chapter"]]
    part = ""
    if step["kind"] == "take" and step["part"][1] > 1:
        part = f"test task {step['part'][0]} of {step['part'][1]}: {step['case']['variant']}"
    return f"Chapter {step['chapter']}: {name}", kind, should, part


def new_chapter(step: dict) -> bool:
    return step["kind"] == "test" or step["part"][0] == 1


def banner(step: dict) -> None:
    """The chapter's title block. A new chapter starts on a clean screen, so the chapters are easy to tell
    apart (and to cut between) in the video; a chapter's second test task keeps the screen."""
    title, kind, should, part = chapter_title(step)
    if new_chapter(step):
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()
        say("█" * 78)
        say(f"{BOLD}{CYAN} {title.upper()}{RESET}{'   · ' + kind if kind else ''}")
        say("█" * 78)
    else:
        say("\n" + "═" * 78)
        say(f"{BOLD} {title}{RESET}")
    if part:
        say(f"{BOLD} {part[0].upper() + part[1:]}{RESET}")
    say(f" What our agent should do: {should}" if step["chapter"] else f" {should}")
    say("═" * 78)


def end_of_part(step: dict) -> str:
    """The line that closes a test task (or the chapter, after its last one), then the Enter to go on."""
    if step["kind"] == "take" and step["part"][0] < step["part"][1]:
        return pause(f"go to test task {step['part'][0] + 1} of {step['part'][1]}", "rq")
    say(f"\n{BOLD}{'■' * 3} End of {chapter_title(step)[0].split(':')[0].lower()} {'■' * 3}{RESET}")
    return pause("go to the next chapter", "rq")


def title_card(step: dict, note: str = "") -> str:
    """The same title, as a card in the browser window, shown until the take's app pages start."""
    from html import escape
    title, kind, should, part = chapter_title(step)
    head, _, name = title.partition(": ")
    return (f"<div style='margin-top:12vh'><div style='font-size:22px;letter-spacing:.12em;color:#c45a00;"
            f"text-transform:uppercase'>{escape(head)}{' · ' + escape(kind) if kind else ''}</div>"
            f"<h1 style='font-size:44px;margin:.25em 0;color:#222'>{escape(name)}</h1>"
            + (f"<div style='font-size:22px;color:#555;margin-bottom:1em'>{escape(part)}</div>" if part else "")
            + f"<p style='font-size:22px'><b>What our agent should do:</b> {escape(should)}</p>"
            + (f"<p style='color:#888'>{note}</p>" if note else "") + "</div>")


def show_command(shown: str) -> None:
    say(f"\n{BOLD}$ {shown}{RESET}")


def run(argv: list[str], log: Path | None = None) -> int:
    """Run a command in the repo root, its output on screen as it comes (and into `log`)."""
    env = os.environ | {"PYTHONUNBUFFERED": "1"}
    proc = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, text=True, bufsize=1)
    out = log.open("w") if log else None
    started = time.time()
    try:
        for line in proc.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            if out:
                out.write(line)
    finally:
        proc.wait()
        if out:
            out.close()
    say(f"{DIM}(finished in {time.time() - started:.0f} s, exit code {proc.returncode}){RESET}")
    return proc.returncode


# -- the browser page, served from the take's own sandbox on port 8001 -----------------------------

# -- the browser: one window on the right half of the screen, reused for every chapter --------------

APPS = {"chrome": "Google Chrome", "brave": "Brave Browser", "safari": "Safari"}
HOLDING = ("data:text/html,<body style='font:20px -apple-system;padding:40px;color:%23444'>"
           "<h2>Scenario video</h2><p>The app's pages for each take open here.</p><p>Go back to the terminal and press Enter.</p></body>")


def _osascript(script: str) -> str:
    done = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=60)
    if done.returncode != 0:
        raise RuntimeError(done.stderr.strip() or "osascript failed")
    return done.stdout.strip()


class Browser:
    """macOS: opens one window of Chrome, Brave or Safari on the right half of the screen and loads each
    take's app pages in that same window, then hands the focus back to the terminal so Enter still works.
    Elsewhere, or with --browser default, it falls back to the system's default browser."""

    def __init__(self, choice: str):
        from scripts.app_driver import find_chrome
        self.driver = None
        if choice == "auto":
            choice = "drive" if find_chrome() else next(
                (k for k in ("chrome", "safari") if Path(f"/Applications/{APPS[k]}.app").exists()), "default")
        if sys.platform != "darwin" and choice in APPS:
            choice = "default"
        self.choice, self.window = choice, None
        self.terminal = os.environ.get("__CFBundleIdentifier")   # the app this terminal runs in

    def _refocus(self) -> None:
        if self.terminal:
            try:
                _osascript(f'tell application id "{self.terminal}" to activate')
            except Exception:
                pass

    def _right_half(self) -> str:
        try:
            _, _, width, height = (int(v) for v in _osascript(
                'tell application "Finder" to get bounds of window of desktop').split(", "))
        except Exception:
            width, height = 1440, 900
        return f"{{{width // 2}, 25, {width}, {height}}}"

    def _new_window(self, url: str) -> None:
        app, bounds = APPS[self.choice], self._right_half()
        if self.choice == "safari":
            script = (f'tell application "Safari"\nactivate\nmake new document with properties {{URL:"{url}"}}\n'
                      f'set bounds of front window to {bounds}\nreturn id of front window\nend tell')
        else:
            script = (f'tell application "{app}"\nactivate\nset w to make new window\nset bounds of w to {bounds}\n'
                      f'set URL of active tab of w to "{url}"\nreturn id of w\nend tell')
        self.window = _osascript(script)

    def start(self) -> None:
        if self.choice == "drive":
            from scripts.app_driver import AppDriver, find_chrome, screen_right_half
            position, size = screen_right_half()
            self.driver = AppDriver(find_chrome(), recording._jobs_dir() / "chrome-profile", position=position, size=size)
            try:
                self.driver.start()
                self.driver.message("<h2>Scenario video</h2><p>After each take, this window opens the app and "
                                    "clicks through its pages.</p><p>Go back to the terminal and press Enter.</p>")
                say(f"{DIM}Opened a Chrome window on the right half; the script will click through the app in it.{RESET}")
            except Exception as exc:
                say(f"{RED}Could not start Chrome for the app tour ({exc}); opening page links instead.{RESET}")
                self.driver, self.choice = None, "default"
            self._refocus()
            return
        if self.choice not in APPS:
            return
        try:
            self._new_window(HOLDING)
            say(f"{DIM}Opened a {APPS[self.choice]} window on the right half of the screen.{RESET}")
        except Exception as exc:
            say(f"{RED}Could not open {APPS[self.choice]} ({exc}); using the default browser instead.{RESET}")
            self.choice = "default"
        self._refocus()

    def stop(self) -> None:
        if self.driver:
            self.driver.stop()
            self.driver = None

    def show(self, url: str) -> None:
        if self.choice == "none":
            return
        if self.driver:
            self.driver.goto(url)
            return
        if self.choice == "default":
            webbrowser.open(url)
            return
        app = APPS[self.choice]
        tab = "current tab" if self.choice == "safari" else "active tab"
        try:
            _osascript(f'tell application "{app}" to set URL of {tab} of window id {self.window} to "{url}"')
        except Exception:
            try:
                self._new_window(url)   # the window was closed: open a new one
            except Exception as exc:
                say(f"{RED}Could not open the page in {app}: {exc}{RESET}")
        self._refocus()


class Viewer:
    def __init__(self, browser: Browser):
        self.proc: subprocess.Popen | None = None
        self.browser = browser

    def stop(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            if sys.platform == "win32":   # Windows has no SIGINT for a child process; terminate it
                self.proc.terminate()
            else:
                self.proc.send_signal(signal.SIGINT)
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def start(self, argv: list[str], env: dict | None = None) -> None:
        self.stop()
        log = (recording._jobs_dir() / "video-viewer.log").open("w")
        self.proc = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL)
        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{PORT}/traces", timeout=0.5)
                return
            except Exception:
                if self.proc.poll() is not None:
                    raise RuntimeError(f"the page server stopped; see state/recording-ui/video-viewer.log")
                time.sleep(0.25)

    def open(self, label: str, path: str) -> None:
        url = f"http://127.0.0.1:{PORT}{path}"
        say(f"{CYAN}→ App page: {BOLD}{label}{RESET}{CYAN}   {url}{RESET}")
        self.browser.show(url)

    def message(self, text: str) -> None:
        """A plain note in the browser window, for chapters that run in the terminal only."""
        self.stop()
        if self.browser.driver:
            self.browser.driver.message(text)
            return
        self.browser.show("data:text/html,<body style='font:20px -apple-system;padding:40px;color:%23444'>"
                          + quote(text) + "</body>")


def app_pages(entry: dict, result: dict, practice: bool) -> list[tuple[str, str]]:
    """The real app's pages this take reaches, served from its own sandbox: its run trace, each
    request it works on, each thread, the queue and the approvals."""
    import yaml
    from sandbox.inbox import request_id
    task = yaml.safe_load((ROOT / entry["file"]).read_text())
    threads = [i["thread"] for i in (task.get("inputs") or [task["input"]])]
    pages = [("Run trace (the check, then every step)",
              f"/traces/run/{'_free/' if practice else ''}{result['arm']}/{result['run_id']}")]
    if len(threads) > 1:
        pages.append(("Requests (all of this take's requests)", "/"))
    pages += [(f"Request {request_id(t)}", f"/requests/{quote(request_id(t))}") for t in threads]
    pages += [(f"Threads: {t}", f"/threads?thread={quote(t)}") for t in threads]
    pages += [("Queue", "/queue"), ("Approvals", "/approvals")]
    return pages


def take_server(result: dict, practice: bool) -> list[str]:
    """The take's own serve command, but reading a copy of only this take's records: the app's alerts
    banner reads every span under results/ on every page, which takes minutes with the whole results/."""
    folder = Path(result["record_path"]).parent
    root = recording._jobs_dir() / "viewer-results"
    shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(folder, (root / records.FREE / folder.name) if practice else (root / folder.name))
    argv = shlex.split(result["serve_command"])
    argv = [f"PROJECT_RESULTS_DIR={root}" if a.startswith("PROJECT_RESULTS_DIR=") else a for a in argv]
    if "--port" in argv:
        argv[argv.index("--port") + 1] = str(PORT)
    return argv


def app_tour(entry: dict, result: dict, practice: bool) -> list[tuple[str, list[tuple]]]:
    """What the script does in the app after a take, one step per Enter: each step is a list of
    ("click", "nav"|"href", value, fallback path), ("scroll", heading) or ("open", path)."""
    import yaml
    from sandbox.inbox import request_id
    task = yaml.safe_load((ROOT / entry["file"]).read_text())
    threads = [i["thread"] for i in (task.get("inputs") or [task["input"]])]
    run = f"/traces/run/{'_free/' if practice else ''}{result['arm']}/{result['run_id']}"
    steps = [("Open the app", [("open", "/")]),
             ("Run traces → this run: the check", [("click", "nav", "Run traces", "/traces"), ("click", "href", run, run)]),
             ("The trace, step by step", [("scroll", "Step by step")])]
    for t in threads:
        rid = request_id(t)
        steps += [(f"Requests → {rid}", [("click", "nav", "Requests", "/"), ("click", "href", f"/requests/{rid}", f"/requests/{rid}")]),
                  ("The request: reports, charts, pending records", [("scroll", "Reports")])]
    for t in threads:
        steps.append((f"Threads → {t}", [("click", "nav", "Threads", "/threads"),
                                         ("click", "href", f"/threads?thread={quote(t)}", f"/threads?thread={quote(t)}")]))
    steps += [("Queue", [("click", "nav", "Queue", "/queue")]), ("Approvals", [("click", "nav", "Approvals", "/approvals")])]
    return steps


def do_step(browser: "Browser", ops: list[tuple]) -> None:
    base = f"http://127.0.0.1:{PORT}"
    if browser.driver:
        for op in ops:
            try:
                if op[0] == "open":
                    browser.driver.goto(base + op[1])
                elif op[0] == "click":
                    browser.driver.click(op[1], op[2], base + op[3])
                else:
                    browser.driver.scroll_to(op[1])
            except Exception as exc:
                say(f"{RED}The browser step failed: {exc}{RESET}")
        return
    urls = [op[-1] for op in ops if op[0] in ("open", "click")]
    if urls:
        browser.show(base + urls[-1])


# -- one step ----------------------------------------------------------------------------------------

def record_take(step: dict, practice: bool, viewer: Viewer, ledger: Path) -> None:
    entry = step["case"]
    while True:
        banner(step)
        viewer.message(title_card(step, "The test task and the run are in the terminal; the app's pages follow."))
        pause("show the test task")
        show_command(f"cat {entry['file']}")
        say((ROOT / entry["file"]).read_text().rstrip())
        arm = recording.next_arm(entry["id"], practice)
        argv, shown = recording.take_command(entry["id"], arm, practice)
        if pause(f"run it (take {arm})", "s") == "s":
            return
        show_command(shown)
        code = run(argv)
        result = recording.take_result(arm, practice)
        if result.get("status") != "finished":
            say(f"\n{RED}{BOLD}The take did not finish (exit code {code}).{RESET} Read the lines above. Nothing was judged.")
            write_ledger(ledger, step, arm, None, f"did not finish (exit {code})", "")
            if pause("go on", "rq") == "r":
                continue
            return
        result["arm"] = arm
        passed = result["grounded_pass"]
        reason = result["check"]["reason"] if isinstance(result["check"], dict) else result["check"]
        say("\n" + "─" * 30 + " RESULT " + "─" * 40)
        say(f" {GREEN if passed else RED}{BOLD}Check: {'PASS' if passed else 'FAIL'}{RESET}  {reason}")
        say(f" Run ID: {BOLD}{result['run_id']}{RESET}")
        say(f" Saved in: {os.path.relpath(result['record_path'], ROOT)}")
        if result.get("source_changed"):
            say(f" {RED}The code changed during the take: record it again.{RESET}")
        viewer.start(take_server(result, practice))
        say(f"{DIM}The take's own app (its saved sandbox) is now on port {PORT}, in the browser window. Look only:"
            f" don't click Send, Approve or Discard there.{RESET}")
        steps = app_tour(entry, result, practice)
        for i, (label, ops) in enumerate(steps):
            say(f"{CYAN}→ In the app: {BOLD}{label}{RESET}")
            do_step(viewer.browser, ops)
            nxt = steps[i + 1][0] if i + 1 < len(steps) else None
            if nxt and pause(f"{nxt}", "s") == "s":
                break
        judge = "not required"
        if result["judge_required"] and not practice:
            argv, shown = recording.judge_command(result["record_path"], result["run_id"])
            if pause("run the judge on this run", "s") != "s":
                show_command(shown)
                run(argv)
                verdict = recording.take_result(arm).get("judgment")
                if verdict:
                    judge = "PASS" if verdict["passed"] else "FAIL"
                    say(f" {GREEN if verdict['passed'] else RED}{BOLD}Judge: {judge}{RESET}  {verdict['reason']}")
                else:
                    judge = "no verdict saved"
                    say(f" {RED}No verdict was saved; read the lines above.{RESET}")
            else:
                judge = "skipped"
        elif result["judge_required"]:
            judge = "not run (practice)"
        write_ledger(ledger, step, arm, result, "PASS" if passed else "FAIL", judge)
        if end_of_part(step) != "r":
            return


def record_test(step: dict, viewer: Viewer, ledger: Path) -> None:
    key = step["key"]
    while True:
        banner(step)
        argv, shown = recording.test_command(key)
        viewer.message(title_card(step, "This chapter runs as tests in the terminal: no model call, no app pages."))
        if isinstance(key, int):
            if pause("show the test (what it seeds and scripts)", "s") != "s":
                for t in recording.test_source(key):
                    show_command(f"# {t['file']}: {t['name']}")
                    say(t["source"].rstrip())
        if pause("run the tests", "s") == "s":
            return
        folder = recording._results_root() / recording.VIDEO_TESTS
        folder.mkdir(parents=True, exist_ok=True)
        log_name = f"{key if isinstance(key, str) else f'ch{key:02}'}-{time.strftime('%Y%m%d-%H%M%S')}.log"
        show_command(shown)
        code = run(argv, folder / log_name)
        say("\n" + "─" * 30 + " RESULT " + "─" * 40)
        say(f" {GREEN if code == 0 else RED}{BOLD}{'OK' if code == 0 else 'FAILED'}{RESET}  (output saved in "
            f"results/{recording.VIDEO_TESTS}/{log_name})")
        write_ledger(ledger, step, log_name, None, "OK" if code == 0 else "FAILED", "")
        if end_of_part(step) != "r":
            return


def write_ledger(path: Path, step: dict, arm: str, result: dict | None, outcome: str, judge: str) -> None:
    if not path.exists():
        path.write_text("| Chapter | Test task / test | Take or log | Run ID | Check | Judge | Recorded |\n"
                        "|---|---|---|---|---|---|---|\n")
    what = step["case"]["file"] if step["kind"] == "take" else recording.test_command(step["key"])[1]
    with path.open("a") as f:
        f.write(f"| {step['chapter'] or 'last'} | `{what}` | `{arm}` | `{(result or {}).get('run_id', '')}` | "
                f"{outcome} | {judge} | {time.strftime('%Y-%m-%d %H:%M')} |\n")


def pick_port(wanted: int) -> int:
    """The take's page server port: 8001 if it is free, else any free port. A frozen server left by an
    earlier run can hold 8001 without answering, so test by binding, not by asking it for a page."""
    import socket
    with socket.socket() as s:
        try:
            s.bind(("127.0.0.1", wanted))
            return wanted
        except OSError:
            pass
    from scripts.app_driver import _free_port
    port = _free_port()
    say(f"{DIM}Port {wanted} is taken (maybe a server left from an earlier run); the take's app uses port {port}.{RESET}")
    return port


def preflight(practice: bool, steps: list[dict]) -> None:
    source = records.source(ROOT)
    say(f"Build {str(source.get('commit'))[:10]} · {'clean' if source.get('dirty') is False else 'UNCOMMITTED CODE'}")
    live = any(s["kind"] == "take" for s in steps) and not practice
    if live and source.get("dirty") is not False:
        raise SystemExit(f"{RED}Commit the code first: live takes refuse uncommitted source.{RESET}")
    if live and not os.environ.get("OPENAI_API_KEY"):
        raise SystemExit(f"{RED}No API key: export OPENAI_API_KEY in this shell, or create .env and start with python scripts/with_env.py -m scripts.record_video ...{RESET}")
    global PORT
    PORT = pick_port(PORT)
    if practice:
        say(f"{RED}{BOLD}PRACTICE: a free fake model. Not evidence; don't use these clips.{RESET}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--person", choices=sorted(PEOPLE), required=True)
    parser.add_argument("--start-at", type=int, default=1, metavar="N")
    parser.add_argument("--only", type=int, action="append", metavar="N")
    parser.add_argument("--practice", action="store_true")
    parser.add_argument("--browser", choices=["auto", "drive", "chrome", "brave", "safari", "default", "none"], default="auto",
                        help="auto/drive: the script opens Chrome and clicks through the app itself; "
                             "chrome/brave/safari/default: only load each page")
    parser.add_argument("--no-browser", action="store_true", help="same as --browser none")
    args = parser.parse_args(argv)
    steps = plan(args.person, args.start_at, args.only)
    if not steps:
        parser.error("no chapters to record with those options")
    preflight(args.practice, steps)
    ledger = recording._results_root() / f"video-takes-{args.person}{'-practice' if args.practice else ''}.md"
    def _interrupt(signum, frame):   # a closed terminal or a kill stops the page server too
        raise KeyboardInterrupt
    for name in ("SIGTERM", "SIGHUP", "SIGBREAK"):   # SIGHUP is POSIX only; SIGBREAK is Windows only
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), _interrupt)
    browser = Browser("none" if args.no_browser else args.browser)
    viewer = Viewer(browser)
    chapters = sorted({s["chapter"] for s in steps if s["chapter"]})
    say(f"{args.person}: {len(steps)} steps, chapters {chapters[0]}–{chapters[-1]}"
        f"{' and the last chapter' if steps[-1]['chapter'] is None else ''}. Results go to "
        f"{os.path.relpath(ledger, ROOT)}.")
    browser.start()
    say("Put this terminal on the left half; the browser is on the right. Start the screen recording now.")
    try:
        for step in steps:
            (record_take(step, args.practice, viewer, ledger) if step["kind"] == "take"
             else record_test(step, viewer, ledger))
        say(f"\n{GREEN}{BOLD}Done.{RESET} Your results: {os.path.relpath(ledger, ROOT)}")
    except KeyboardInterrupt:
        say(f"\nStopped. Resume with --start-at <chapter>. Results so far: {os.path.relpath(ledger, ROOT)}")
    finally:
        viewer.stop()
        browser.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
