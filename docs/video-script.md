# Scenario video script: one terminal, press Enter

*claudea, 2026-12-10. The commands and recording rules come from [recording.md](recording.md). This page covers
setup and the Enter-by-Enter flow. What to say is in [video-say.md](video-say.md).*

**claudea records chapters 1–14; Myron records chapters 15–32 and the last chapter.** Each person records their own
section as one continuous video, and the two are joined in order. ⏎ means press Enter in the terminal.

## How it works

One command runs your whole section. It stops before each step and waits for Enter:

| You press | The terminal (left half) | The browser (right half): **the real app** |
|---|---|---|
| (new chapter) | a clean screen with the big **CHAPTER N: NAME** title, the type, and *what our agent should do* | a title card with the same |
| ⏎ **show the test task** | prints `$ cat tasks/launch/….yaml` and the task | — |
| ⏎ **run it** | prints the command and runs the take on the real model, in full, nothing cut. Then the **RESULT**: Check PASS/FAIL, the reason, and the run ID | **Run traces** page for this run: the green/red check box, then every step |
| ⏎ next app page | the step's name | **Request** page (`/requests/REQ-…`): file, thread, reports, chart, pending records |
| ⏎ next app page | | **Threads** page for the request's thread: what went out and what came back |
| ⏎ next app page | | **Queue** |
| ⏎ next app page | | **Approvals** |
| ⏎ **run the judge** (⭐ only) | runs the judge and prints **Judge: PASS/FAIL** and its reason | — |
| ⏎ **go to test task 2 of 2** (chapters 2, 3, 11, 12, 14) | the next test task's title, same chapter | the title card |
| ⏎ **go to the next chapter** | after `■■■ End of chapter N ■■■` | — |

The browser is the actual Sales Analyst app, with its own menu, serving **that take's saved sandbox** (on port 8001, or another free port if 8001 is taken).
Batch chapters (5, 6, 11b, 14a, 22) also show the **Requests** list and one request page and thread per request.
Type **s** then Enter at an app page to skip the rest of the pages.

At the result you can also type **r** then Enter for a retake (new arm, the old one is kept), or **q** to quit.
Resume later with `--start-at N`.

Chapters 20 and 28–32 (and the last chapter) are tests and don't touch the app. **⏎ show the test** prints its
source (what it seeds and scripts) in the terminal, then **⏎ run the tests** runs it and prints **OK/FAILED**.

## Rules (from the handout)

1. **Record on the agreed final build.** The first line says `Build … · clean`. If it says `UNCOMMITTED CODE`, the
   live takes refuse to run: stop and ask. Never change `switches.yaml` or code to make a take pass.
2. **Nothing cut, nothing sped up**, from the Enter that runs a take to its result. Cut only between chapters if you
   must.
3. **A failing take stays in.** Read the reason out loud. Don't retake just to get a PASS. If you do retake (**r**),
   say why, and keep both takes.
4. **The app pages are look-only.** They're the real app, serving the take's own saved sandbox.
   Don't click Send, Approve or Discard, and don't type in its chat. Approvals are scripted
   in each test task (`approvals:`), so they show as already decided.
5. **Never show the key.** It's read by `scripts/with_env.py` and never printed.
6. **⭐ = a judge also decides.** A judged case passes only when the check *and* the judge pass.

## Setup (once, before you hit record)

```sh
cd <your path to>/agentic-ai-project
git switch <the agreed final branch> && git pull
source .venv/bin/activate
git status --short                   # nothing, or only traces/ and results/
```

1. Make the terminal font big (⌘+ two or three times). Put the terminal on the **left half** of the screen.
2. You don't need to open or click anything in the browser. When the runner starts, it opens **its own Chrome
   window on the right half of the screen**. After each take, **the script clicks through the real app in that
   window for you**: it opens the app, clicks **Run traces**, then this run, scrolls to **Step by step**, clicks
   **Requests** and the request, scrolls to **Reports**, clicks **Threads** and the thread, then **Queue** and
   **Approvals**. Each Enter does the next click, and each link is highlighted in orange just before it's clicked.
   Focus stays in the terminal. To show a page as it is without clicking, use `--browser chrome` (loads each page
   directly) or `--browser none`.
3. Start the screen recording, then run your section:

```sh
python scripts/with_env.py -m scripts.record_video --person claudea     # chapters 1–14
python scripts/with_env.py -m scripts.record_video --person myron       # chapters 15–32, then make test and make check
```

   If your key is exported in your shell (`echo ${OPENAI_API_KEY:+set}` prints `set`) and there is no `.env`,
   leave out `scripts/with_env.py`: `python -m scripts.record_video --person claudea`.
4. When it says **Done**, stop recording. Then commit your evidence (see [After recording](#after-recording)).

## What to say

What to say for each chapter, step by step, is in **[video-say.md](video-say.md)**: claudea's section for
chapters 1–14, then Myron's for 15–32 and the last chapter.

---

## After recording

Each take is saved in `results/<arm>/`, each verdict in `results/judgments/`, each test output in
`results/video-tests/`. Your list of everything you recorded, with chapter, take, run ID, check and judge, is in
`results/video-takes-<you>.md`. These are evidence files: committing them doesn't count as a code change.

```sh
git add results/video-* results/judgments/ results/video-tests/ results/video-takes-<you>.md
git commit -m "Video takes: chapters <a>-<b>"
git push
```

Don't commit `results/_free/practice-*` or `video-takes-<you>-practice.md`. For the README's chapter table, send
Abraham your `video-takes-<you>.md` and the start time of each chapter in your video.

## Handout checklist (Submitting, item 2)

| The handout asks | Where it is |
|---|---|
| Each chapter opens with number, name, what the agent should do | The terminal's clean-screen title block and the browser's title card |
| The test task (for 20 and 28–32, the test: what it seeds and scripts) | `cat` in the terminal, or ⏎ show the test |
| The command that runs it | Printed in the terminal before it runs, and in **Trace** (top) |
| The run itself, in full, nothing cut | The terminal, from Enter to the RESULT block |
| In the app's pages: threads, approvals, queue, traces | The real app on the right: Run traces, Request, Threads, Queue, Approvals |
| The check's pass or fail, the sandbox evidence, the run's ID | The RESULT block, and the check box on the Run traces page |
| The judge's verdict where one applies | ⏎ run the judge, in the terminal |
| 2, 3, 11, 12, 14 and 20 show each of their test tasks | The runner takes each one in turn |
| 28–32: switch off then on, or one run and what blocks it | The security test output |
| A failing scenario is shown failing | Kept, with its reason read out |
| Last chapter: `make test` in full | Myron's last steps |
