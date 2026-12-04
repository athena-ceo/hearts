Title: URaid spins at 100% CPU forever when stdin is at end of file (SIGTERM with no terminal)

**What happens**

When Maiko enters URaid with no usable terminal on stdin (stdin is /dev/null, or the
terminal has gone away), it never stops: the process uses 100% of a CPU indefinitely and
ignores further SIGTERM. Only SIGKILL ends it. On a Mac we found one that had been
spinning for weeks.

**How to reproduce** (macOS, Medley 260810 / maiko-260319-9259716e, darwin.aarch64 ldex;
the code is the same on master)

    cd medley && ./medley --apps --interlisp --noscroll --id t1 </dev/null >out.txt 2>&1 &
    # wait for the Exec, then
    kill -TERM <pid of ldex>

Idle before the signal: about 2% CPU. After it, `out.txt` ends with

    *Error* Uncaught SIGNAL Terminated: 15 (15).
    Please record the signal and code information
    and do a 'v' before trying anything else.
    Enter the URaid

and `ps` shows ldex at 100% CPU, state R, for ever. A second `kill -TERM` changes nothing.

**Cause**

1. `int_panic_init()` (timer.c) routes SIGTERM, SIGQUIT, SIGSEGV, SIGBUS, SIGILL and SIGSYS
   to `panicuraid()`, which calls `error()`, i.e. URaid. So the ordinary way to ask a process
   to stop (SIGTERM, also what Activity Monitor's Quit and `pkill` send) drops into an
   interactive debugger instead.
2. `error()` (common.c) reads a command with

       for (ptr = URaid_inputstring; (*ptr = getchar()) != '\n'; ptr++) {}

   `getchar()` returns EOF for ever at end of file; EOF is never `'\n'`, so the loop never
   ends, and it also writes past the end of `URaid_inputstring[URMAXCOMM]` into whatever
   follows it. In our sample the overrun then faulted inside the handler and the stack shows
   `error` -> `_sigtramp` -> `error` -> `device_before_raid` -> `0xffffffffffffffff`.
3. The `/dev/tty` reopen above it only happens when `fcntl(F_GETFL)` is neither O_RDONLY
   nor O_RDWR; /dev/null opened read-only passes that test, so nothing reopens.
4. SIGTERM is blocked while its own handler runs, so a second SIGTERM is never delivered.

**Suggested fix**

- In the URaid read loop, stop at EOF (and bound the index by URMAXCOMM), and when stdin
  is at end of file or not a terminal (`!isatty(0)`), print the error and `exit()` instead
  of entering URaid.
- Treat SIGTERM as a request to exit (as SIGHUP already is), not as a panic.

Happy to test a patch.
