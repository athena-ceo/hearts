<!-- Copyright (c) 2026 Athena Decision Systems SAS. -->

# A test suite for Maiko — plan

Status: agreed 2026-12-04 (Harley); steps 1 and 2 built and published as
[athena-ceo/maiko-tests](https://github.com/athena-ceo/maiko-tests) (93 pass, 5 known failures).

## Why

Maiko, Medley's virtual machine, has no automated tests: its GitHub build only checks that it
compiles. The Medley project's own test cases (Interlisp/test) are about 2,400 files, mostly for
the Lisp language, run by hand inside Medley, untouched since December 2023.

Both Maiko bugs we found this autumn would have been caught by an ordinary test of the emulator
as a running program: Interlisp/medley#2821 (a Medley can't rejoin its NetHub after the hub goes
away, MEDLEY-ISSUES M12) and #2826 (after a quit signal with no terminal, the emulator spins at
100% CPU for ever, M14).

The aim is a suite that anyone can run against any Maiko build, on a Mac or on Linux, and that
says pass or fail for each behaviour, so that a change to Maiko cannot quietly break the machine.

## Where it lives, and how it is presented

- **Its own repository**, `maiko-tests`, under Harley's GitHub, public, MIT-licensed like Maiko.
  It is never vendored into HEARTS; HEARTS runs it against the emulator it ships with.
- **Stated plainly in the README:** written by an AI, directed by Harley; not every test is
  reviewed by a person (Harley, 2026-12-04), so the README says not to assume it. That bears on
  the Medley project's open discussion of AI contributions (Interlisp/medley#2612), and keeps the option of offering it
  upstream later.
- **It changes no Maiko code.** A fix it motivates is reported as an issue, described in words
  (as #2826 was), and left to the maintainers.
- **Interlisp/test has no licence**, so its files are not copied in: the runner fetches them
  from their repository at a pinned commit when a run needs them.

## How a test runs

One command, `./run [--maiko DIR] [--medley DIR] [--only NAME…]`:

- `--maiko` is any emulator build (a release's `maiko/`, or a fresh `makeright x`); `--medley` is
  a Medley release, for its sysouts. Defaults: the newest release found under `~/medley-*`.
- **Headless.** Each test gets its own virtual X display (Xvfb, which XQuartz ships on the Mac
  and Debian ships on Linux), its own Medley id and its own scratch directory. Nothing appears
  on the screen and nothing is written to `~/il`. Checked 2026-12-04: the 260810 release boots
  under Xvfb on the Mac, runs a script given as REM.CM, writes a result file and logs out.
- **A test is a small Python function** (standard library only), with the Interlisp forms Medley loads at boot. It
  starts the emulator, acts on it (a signal, a dropped hub, a closed display), and checks what
  happened: exit status, CPU use, files written, lines in the transcript.
- **Every run ends clean.** The runner kills each emulator it started with SIGKILL (never a
  plain kill: #2826) and removes its scratch directory, even when interrupted.
- **Pass or fail, nothing skipped.** A test of a known bug fails until the bug is fixed; the
  summary names its issue, so a red line is either a known issue or news.
- Output: one line per test, a summary, an exit status, and a JUnit file for CI.

## What it tests

### Layer 1 — the emulator as a program (first)

Each starts Medley headless, with stdin at end of file unless said otherwise.

| Test | Pass when |
|---|---|
| boots, each sysout (lisp, full, apps) | a script's result file appears; LOGOUT exits with status 0 |
| idles quietly | under 5% of a CPU averaged over 30 s at the Exec |
| SIGTERM, no terminal | exits within 5 s (fails today: #2826) |
| SIGTERM, with a terminal | URaid waits at under 1% CPU; `e`, `y` exits |
| SIGHUP | exits within 5 s |
| display goes away | Xvfb killed under it: the emulator exits within 5 s |
| SAVEVM and resume | a value set before `(SAVEVM)` is there after a restart from the vmem file |
| file round trip | a file written through `{DSK}` reads back byte for byte, names with spaces, `_` and non-ASCII included |
| subprocess | `CREATE-PROCESS-STREAM` runs `echo` and reads its line (the M2 path) |
| NetHub join | a NetHub-enabled build joins `nethub.py` and exchanges a packet with a second Medley |
| NetHub rejoin | hub stopped and restarted; `(RESTART.ETHER)` reconnects (fails today: #2821) |

The NetHub tests need an emulator built with NetHub support; they fail with a clear message
when given one without it.

### Layer 2 — the instruction set

- **The opcode tests that exist.** Interlisp/test's `maiko/auto/OPCODES.TEST` already checks
  itself: BITBLT against a simulation of the Mesa PrincOps, the stack opcodes and their
  fallbacks, unwinding, closures, free variables, array reads and writes for every element
  type, boxed and unboxed arithmetic, transcendentals. Its harness is `tools/DO-TEST`. Run both
  headless and report each test. (Their saved results of 2022 show the two BITBLT tests failing;
  the first run tells us whether that still holds.)
- **Comparison between builds.** A corpus of small Lisp programs whose printed output is
  compared, byte for byte, between the build under test and a reference build (the release
  emulator). No answers written by hand: a difference is the finding. Starts with the opcode
  areas above, then garbage-collector stress (allocate and drop until several collections have
  run), deep recursion, and big numbers.

### Layer 3 — C pieces that stand alone (later, thin)

Byte swapping, the NetHub frame reader, URaid's command reader. Compiled with a small test main
against Maiko's sources. Most of Maiko needs a running image, so this layer stays small.

## Where it runs

- **On the Mac,** by hand: `./run` against the release and against a local build.
- **GitHub Actions,** in the new repository: macOS arm64 and Linux x86_64, each building Maiko
  from a given ref (default: the latest release tag, and `master` nightly) and downloading the
  matching Medley release. X11 first; SDL (with its dummy video driver) once layer 1 is green on
  X11.

## Order of work

1. Runner and layer 1 on the Mac, against the 260810 release and against today's patched build
   (`docs/maiko-uraid-eof.patch`): the stock build fails "SIGTERM, no terminal", the patched one
   passes. That is the proof the runner sees what it claims to see.
2. The opcode tests from Interlisp/test, headless.
3. The comparison corpus.
4. GitHub Actions: macOS and Linux.
5. Layer 3.
6. Once it has caught something real, show it to the Medley project (Harley's call, when and
   how).

Each step ends with the suite runnable and its tests checked by running them (good, fixed and
deliberately broken builds); Harley reviews the step, not necessarily each test.

## Questions for Harley

1. **Repository:** `maiko-tests` under `athena-ceo`, public from the start? (Recommended: yes.
   Public makes the AI-assisted label and the review rule visible, which is the point.)
2. **HEARTS:** should HEARTS's own push gate run layer 1 against the emulator it uses?
   (Recommended: not yet; only once the suite is stable.)
