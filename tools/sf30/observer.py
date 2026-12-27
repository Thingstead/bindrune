"""Linux grading for the pinned discovery, refusal and unresolved init rehearsals."""
from dataclasses import dataclass
from hashlib import sha256
import json
import re

ROOTS = ("/tmp/demo/api", "/tmp/demo/app")
RUNTIME = {"/sys/kernel/mm/transparent_hugepage/hpage_pmd_size", "/sys/fs/cgroup/cpu.max",
           "/proc/self/cgroup", "/proc/self/mountinfo", "/proc/self/auxv"}
CONTROLS = frozenset({"list", "read", "write", "child", "refused", "denied"})


def digest(raw):
    return sha256(raw).hexdigest()


@dataclass(frozen=True)
class Observation:
    before: frozenset[str]
    after: frozenset[str]
    complete: bool
    unexpected: bool
    stable: bool

    def verdict(self, *, require_publish=False):
        if self.unexpected or not self.stable:
            return "failed"
        if not self.complete or self.before != CONTROLS or self.after != CONTROLS:
            return "blocked"
        # This adapter has no conditional-publish evidence.
        return "blocked" if require_publish else "ready"


def calls(trace):
    for pid, call, _, _ in intervals(trace):
        yield pid, call


def intervals(trace):
    """Rejoin calls in completion order without losing their starting line."""
    pending = {}
    end = 0
    for end, line in enumerate(trace.splitlines(), 1):
        start = end
        fields = line.split(None, 1)
        if len(fields) != 2 or not fields[0].isdigit():
            yield "", "gap", start, end
            continue
        pid, call = fields
        if pid in pending and not call.startswith("<... "):
            yield pid, "gap", start, end
        if call.startswith("<... "):
            resumed = re.fullmatch(r"<\.\.\. (\w+) resumed>(.*)", call)
            prefix, start = pending.pop(pid, ("", end))
            if not resumed or not prefix.startswith(resumed[1] + "("):
                yield pid, "gap", start, end
                continue
            call = prefix + resumed[2]
        if call.endswith("<unfinished ...>"):
            pending[pid] = call.removesuffix("<unfinished ...>").rstrip(), start
        else:
            yield pid, call, start, end
    if pending or not trace.endswith("\n"):
        yield "", "gap", end, end


def controls(trace):
    patterns = {
        "list": r"getdents64\(\d+</tmp/control>.* = [1-9]",
        "read": r"read\(\d+</tmp/control/sample>.* = [1-9]",
        "write": r"write\(\d+</tmp/control/out>.* = [1-9]",
        "child": r'execve\("/bin/ls",.* = 0$',
        "denied": r'openat\(.*"control/denied", O_RDONLY.* = -1 EACCES ',
        "refused": r'connect\(.*htons\(1\).*"127\.0\.0\.1".* = -1 ECONNREFUSED ',
    }
    seen = set()
    children, executed, succeeded, listed = set(), set(), set(), set()
    clients, refused, denied, failed = set(), set(), set(), set()
    parent = None
    started, ended = set(), set()
    for pid, call in calls(trace):
        if call == "gap" or pid in ended:
            return frozenset()
        started.add(pid)
        if parent is None:
            parent = pid
            if not call.startswith('execve("/bin/sh",') or not call.endswith(" = 0"):
                return frozenset()
        if pid == parent and call.startswith("clone(") and "CLONE_THREAD" not in call:
            child = re.search(r" = ([1-9]\d*)$", call)
            if child and child[1] != parent:
                children.add(child[1])
        if call.startswith('execve("/usr/bin/nc",') and call.endswith(" = 0"):
            clients.add(pid)
        if call == "+++ exited with 1 +++":
            failed.add(pid)
        if call == "+++ exited with 0 +++":
            succeeded.add(pid)
        if call == "+++ exited with 0 +++" or call == "+++ exited with 1 +++":
            ended.add(pid)
        for code, pattern in patterns.items():
            if re.match(pattern, call):
                if code == "child":
                    executed.add(pid)
                elif code == "list" and pid in executed:
                    listed.add(pid)
                elif code in {"read", "write"} and pid == parent:
                    seen.add(code)
                elif code == "refused" and pid in clients:
                    refused.add(pid)
                elif code == "denied":
                    denied.add(pid)
    if children & denied & (failed - clients):
        seen.add("denied")
    if children & refused & failed:
        seen.add("refused")
    if parent in succeeded and children & executed & listed & succeeded:
        seen.update({"child", "list"})
    if started != children | {parent}:
        return frozenset()
    return frozenset(seen if started == ended else ())


def selected(path):
    return any(path == root or path.startswith(root + "/") for root in ROOTS)


DIRECTORY = "O_RDONLY|O_NOCTTY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC|O_DIRECTORY"
ABSENT = re.compile(re.escape(DIRECTORY) + r"\) += -1 ENOENT \(No such file or directory\)")


class PreviewCoverage:
    """Check the pinned ASCII fixture and the visible strace -s 256 bytes."""

    def __init__(self, fixture, stdout):
        files = {"/tmp/demo/" + k: v.encode() for k, v in fixture.items()}
        self.locks = {ROOTS[1] + "/web/" + name: len(files[ROOTS[1] + "/web/" + name])
                      for name in ("package-lock.json", "pnpm-lock.yaml")}
        self.sources = {k: v for k, v in files.items() if selected(k) and k not in self.locks}
        # The pinned tmpfs reports 40 bytes plus 20 per directory entry.
        self.sizes = {k: ("S_IFREG|0400", len(v)) for k, v in files.items() if selected(k)}
        for directory in (*ROOTS, ROOTS[1]+"/tools", ROOTS[1]+"/web"):
            children = {k[len(directory)+1:].split("/")[0] for k in files if k.startswith(directory+"/")}
            self.sizes[directory] = ("S_IFDIR|0700", 40 + 20*len(children))
        self.checkout_end = 0
        self.metadata = set()
        self.positions = {}
        self.sequential = {}
        self.finished = set()
        self.stdout = stdout
        self.written = 0
        self.terminal = 0

    def closed_before(self, poll_start):
        return self.checkout_end < poll_start and self.inputs_complete()

    def stat(self, path, flags):
        if path not in self.sizes:
            return False
        expected = "{st_mode=%s, st_size=%d, ...}, AT_SYMLINK_NOFOLLOW)" % self.sizes[path]
        if not re.fullmatch(re.escape(expected) + r" += 0", flags):
            return False
        if path in self.locks:
            self.metadata.add(path)
        return True

    def transfer(self, fd, path, op, call):
        # A second open must never supply the tail of a first, incomplete read.
        match = re.fullmatch(r'(".*"(?:\.\.\.)?), (\d{1,9})(?:, (\d{1,9}))?\) += (\d{1,9})',
                             call.partition(">, ")[2])
        if not match or (op == "pread64") != (match[3] is not None):
            return False
        requested, count = int(match[2]), int(match[4])
        if not requested or count > requested:
            return False
        if op == "write":
            data, start = self.stdout, self.written
            if count != requested:
                return False
        else:
            if path not in self.sources:
                return False
            data = self.sources[path]
            start = self.positions.get(fd, 0)
            # The subject reads sequentially. Positional reads must prove the
            # same contiguous coverage without overlapping an earlier range.
            offset = int(match[3]) if op == "pread64" else self.sequential.get(fd, 0)
            if offset != start:
                return False
            if count == 0 and start != len(data):
                return False
        end = start + count
        if end > len(data):
            return False
        prefix = data[start:min(end, start + 256)]
        if not prefix.isascii():
            return False
        visible = json.dumps(prefix.decode("ascii"))
        if match[1] != visible + ("..." if count > 256 else ""):
            return False
        if op == "write":
            self.written = end
        else:
            self.positions[fd] = end
            if op == "read":
                self.sequential[fd] = end
        return True

    def close(self, fd, path):
        if fd not in self.positions:
            return True
        self.sequential.pop(fd, None)
        if path not in self.sources or self.positions.pop(fd) != len(self.sources[path]):
            return False
        self.finished.add(path)
        return True

    def inputs_complete(self):
        return (self.metadata == self.locks.keys() and self.finished == self.sources.keys()
                and not self.positions)

    def complete(self, mode):
        return (self.inputs_complete() and self.written == len(self.stdout) > 0
                and self.terminal == (1 if mode == "text" else 0))


def trace_events(trace, cwd="/tmp/demo", *, preview=None, coverage=None, refusal=None, fixture=None, pipe=None):
    """Reduce private Linux events to coverage and policy bits."""
    status = 130 if refusal else 5 if preview else 0
    ancestors = {"/", "/tmp", "/tmp/demo", cwd} if preview else set()
    probes = set()
    started, ended, expected = set(), set(), set()
    reads, lists = set(), set()
    runtime_reads = set()
    signalled = set()
    descriptors = {"0": "/dev/null<char 1:3>", "1": "/tmp/out", "2": "/tmp/err"}
    pipe_fd = None
    probe_end = ready_end = 0
    if refusal:
        # All stdio activity must match the ordered terminal protocol.
        descriptors.clear()
    polls, counters = set(), set()
    observed_cwd = False
    gap = unexpected = exited = output = False
    leader = None
    terminal_end = 0
    phase_start = 0
    inspections = 0
    retained = None
    cancelled = 0
    for pid, call, start, end in intervals(trace):
        if call == "gap":
            gap = True
            continue
        if pid in ended or exited:
            gap |= not call.startswith("+++ exited") or pid in ended
            # Still inspect the record. A violation outranks a gap.
        started.add(pid)
        op = call.partition("(")[0]
        if leader is None:
            leader = pid
            expected.add(pid)
            invocation = ('execve("/tmp/forge", ["/tmp/forge", "discover", "--repo", '
                          '"demo/app=/tmp/demo/app", "--repo", "demo/api=/tmp/demo/api", '
                          '"--format", "json"], ')
            if preview:
                invocation = 'execve("/tmp/forge", ' + json.dumps(["/tmp/forge", *preview]) + ', '
            if call.startswith(invocation) and re.fullmatch(
                    r"0x[0-9a-f]+ /\* 0 vars \*/\) += 0", call[len(invocation):]):
                continue
            gap = True
        inspecting = refusal and refusal.inspecting
        if refusal and refusal.consume(call, pid):
            # Terminal operations are sequential across thread migrations.
            # Runtime activity may overlap them without advancing this boundary.
            gap |= start <= terminal_end
            terminal_end = end
            if call.startswith("read(0<") and inspections == 2 and '"\\3"' in call:
                cancelled = end
            if not inspecting and refusal.inspecting:
                if fixture is None:
                    return False, True
                phase_start = end
                coverage = PreviewCoverage(fixture, b"")
                probes.clear()
                lists.clear()
            elif inspecting and not refusal.inspecting:
                # Listener waits can overlap scans. The closing poll cannot.
                gap |= not (coverage.closed_before(start) and probes == {*ROOTS, cwd}
                            and {*ROOTS, ROOTS[1]+"/tools", ROOTS[1]+"/web"} <= lists
                            and sorted(descriptors.values()) == sorted([*ROOTS, cwd, "/sys/fs/cgroup/cpu.max"]))
                # Forge holds the original directory handles through review.
                if retained is None:
                    retained = descriptors.copy()
                gap |= retained != descriptors
                inspections += 1
                coverage = None
                phase_start = 0
            continue
        if op in {"read", "pread64", "getdents64", "fstat", "fcntl", "close", "write"}:
            fd = re.match(r"\w+\((\d+)<(.+?)>(?:,|\))", call)
            if not fd or " = -1 " in call:
                unexpected = True
                continue
            number, target = fd.groups()
            if pipe is not None and number == "0":
                # Only Go's initial descriptor and read-only flag probes.
                if (pipe_fd is None and re.fullmatch(r"pipe:\[[1-9][0-9]*\]", target)
                        and re.fullmatch(r"fcntl\(0<[^>]+>, F_GETFD\) += 0", call)):
                    pipe_fd = target
                    probe_end = end
                    gap |= target != pipe
                elif (target == pipe_fd and not ready_end
                      and re.fullmatch(r"fcntl\(0<[^>]+>, F_GETFL\) += 0 \(flags O_RDONLY\)", call)):
                    gap |= start <= probe_end
                    ready_end = end
                else:
                    unexpected = True
                continue
            if pipe is not None and ((number == "1" and op == "write") or selected(target) or target in ancestors):
                gap |= not ready_end or start <= ready_end
            if refusal and (selected(target) or target in ancestors):
                if not inspecting and not (op == "close" and cancelled and start > cancelled):
                    unexpected = True
                if inspecting:
                    coverage.checkout_end = end
                if inspecting and start <= phase_start:
                    unexpected = True
                if retained and number in retained and op == "close" and not cancelled:
                    unexpected = True
            if target.startswith("{eventfd-count=") and number in counters and op == "write":
                unexpected |= not call.endswith(" = 8")
                continue
            if descriptors.get(number) != target:
                gap = True
                if op == "write" or not (selected(target) or target in RUNTIME or
                        re.fullmatch(rf"/proc/{leader}/(auxv|mountinfo|cgroup)", target)):
                    unexpected = True
                continue
        if call == f"+++ exited with {status} +++":
            ended.add(pid)
        elif op == "exit_group" and call.startswith(f"exit_group({status})"):
            exited = True
        elif op in {"exit_group", "exit"} or call.startswith("+++ exited with "):
            gap = True
        elif op == "clone" and "CLONE_THREAD" in call:
            child = re.search(r" = (\d+)$", call)
            if child:
                expected.add(child[1])
            else:
                gap = True
        elif op in {"openat", "newfstatat"}:
            match = re.match(r'\w+\((?:AT_FDCWD|\d+)<([^>]+)>, "([^"\\]+)", (.*)', call)
            if not match:
                unexpected = True
                continue
            base, name, flags = match.groups()
            directory = call.split("(", 1)[1].split("<", 1)[0]
            if directory == "AT_FDCWD":
                observed_cwd = True
                gap |= base != cwd
            elif descriptors.get(directory) != base:
                gap = True
            path = name if name.startswith("/") else base if name == "." else base.rstrip("/") + "/" + name
            if pipe is not None and path not in RUNTIME:
                gap |= not ready_end or start <= ready_end
            if inspecting and path not in RUNTIME:
                coverage.checkout_end = end
                if selected(path) and path not in coverage.sizes and name != ".tforge":
                    unexpected = True
            if refusal and start <= phase_start and path not in RUNTIME:
                unexpected = True
                continue
            if refusal and not inspecting and (op != "openat" or path not in RUNTIME):
                # Even a denied probe of a selected root is premature.
                unexpected = True
                continue
            if (preview and op == "openat" and base in {*ROOTS, cwd} and name == ".tforge"
                    and ABSENT.fullmatch(flags)):
                probes.add(base)
                continue
            if ".." in path.split("/") or " = -1 " in flags:
                unexpected = True
            elif op == "openat":
                modes = set(flags.partition(")")[0].split("|"))
                if path in ancestors and flags.partition(")")[0] != DIRECTORY:
                    unexpected = True
                if preview and "O_DIRECTORY" in modes and "O_NOFOLLOW" in modes:
                    modes.remove("O_DIRECTORY")
                if not (selected(path) or path in RUNTIME or path in ancestors) or "O_RDONLY" not in modes or modes - {
                    "O_RDONLY", "O_CLOEXEC", "O_NOFOLLOW", "O_NOCTTY", "O_NONBLOCK"
                }:
                    unexpected = True
                result = re.search(r" = (\d+)<([^>]+)>$", flags)
                resolved = path.replace("/proc/self/", f"/proc/{leader}/")
                if not result:
                    gap = True
                elif result[2] != resolved:
                    unexpected = True
                else:
                    gap |= result[1] in descriptors
                    descriptors[result[1]] = resolved
                    if preview and coverage and resolved in coverage.sources:
                        coverage.positions[result[1]] = 0
            elif preview and coverage and not coverage.stat(path, flags):
                unexpected = True
            elif not selected(path) and path not in {"/", "/tmp", "/tmp/demo"} | ancestors:
                unexpected = True
        elif op in {"read", "pread64", "getdents64"}:
            match = re.match(r"\w+\(\d+<([^>]+)>,.* = (\d+)$", call)
            if not match:
                unexpected = True
                continue
            path, count = match.groups()
            if refusal and int(count) and not selected(path):
                runtime_reads.add(path.replace(f"/proc/{leader}/", "/proc/self/"))
            if selected(path):
                if preview and coverage and op != "getdents64":
                    gap |= not coverage.transfer(number, path, op, call)
                if int(count):
                    (lists if op == "getdents64" else reads).add(path)
            elif op == "getdents64" or not (
                path in RUNTIME or re.fullmatch(rf"/proc/{leader}/(auxv|mountinfo|cgroup)", path)
            ):
                unexpected = True
        elif not refusal and preview and preview[-1] == "text" and re.fullmatch(
                r"ioctl\(1</tmp/out>, TCGETS, 0x[0-9a-f]+\) += -1 ENOTTY \(Not a tty\)", call):
            if pipe is not None:
                gap |= not ready_end or start <= ready_end
            if coverage:
                coverage.terminal += 1
        elif not refusal and op == "write" and call.startswith("write(1</tmp/out>,"):
            if preview and coverage:
                gap |= not coverage.transfer(number, target, op, call)
            output |= bool(re.search(r" = [1-9]\d*$", call))
        elif op == "mmap" and "MAP_ANONYMOUS" in call and ", -1, 0)" in call:
            continue
        elif op in {"close", "fstat"}:
            unexpected |= not call.endswith(" = 0")
            if op == "close":
                if preview and coverage:
                    gap |= not coverage.close(number, target)
                del descriptors[number]
        elif op in {"epoll_create1", "eventfd2"}:
            created = re.search(r" = (\d+)<(anon_inode:\[eventpoll\]|\{eventfd-count=.*\})>$", call)
            if not created or (op == "eventfd2") != created[2].startswith("{"):
                unexpected = True
            else:
                (polls if op == "epoll_create1" else counters).add(created[1])
        elif op in {"epoll_ctl", "epoll_pwait"}:
            poll = re.match(r"\w+\((\d+)<anon_inode:\[eventpoll\]>", call)
            if not poll or poll[1] not in polls:
                gap = True
            if op == "epoll_ctl":
                watched = re.search(r"EPOLL_CTL_ADD, (\d+)<([^>]+)>", call)
                if not watched:
                    unexpected = True
                elif watched[2].startswith("{eventfd-count="):
                    unexpected |= watched[1] not in counters or not call.endswith(" = 0")
                else:
                    # Go probes regular files for pollability. Linux refuses this.
                    checkout = selected(watched[2]) or watched[2] in ancestors
                    if pipe is not None and checkout:
                        gap |= not ready_end or start <= ready_end
                    if refusal and checkout:
                        unexpected |= not inspecting or start <= phase_start
                        if inspecting:
                            coverage.checkout_end = end
                    gap |= descriptors.get(watched[1]) != watched[2]
                    unexpected |= not call.endswith(" = -1 EPERM (Operation not permitted)")
                    unexpected |= not (selected(watched[2]) or watched[2] in ancestors or watched[2] == f"/proc/{leader}/auxv")
            elif " = -1 " in call and " = -1 EINTR " not in call:
                unexpected = True
        elif op == "fcntl" and re.search(r", F_(GETFD|GETFL|SETFL)\b", call):
            continue
        elif op == "tgkill":
            # Go uses SIGURG for async preemption of its own threads.
            signal = re.fullmatch(rf"tgkill\({leader}, (\d+), SIGURG\)\s+= 0", call)
            if signal:
                signalled.add(signal[1])
            else:
                unexpected = True
        elif call.startswith("--- SIGURG "):
            continue
        else:
            # Includes denied attempts, non-thread children and unknown syscalls.
            unexpected = True
    unexpected |= not signalled <= expected
    gap |= pipe is not None and not ready_end
    lifetime = not gap and observed_cwd and started == ended == expected and exited
    if refusal:
        # The pinned Go runtime keeps cpu.max open for scheduler updates.
        runtime = runtime_reads == RUNTIME and list(descriptors.values()) == ["/sys/fs/cgroup/cpu.max"]
        return lifetime and runtime and refusal.complete() and inspections == (2 if fixture is not None else 0), unexpected
    complete = (lifetime and output
                and set(ROOTS) <= lists and {ROOTS[0]+"/Api.csproj", ROOTS[1]+"/web/package.json"} <= reads)
    if preview:
        complete &= (coverage is not None and coverage.complete(preview[-1])
                     and probes == {*ROOTS, cwd}
                     and {ROOTS[1]+"/tools", ROOTS[1]+"/web"} <= lists
                     and {ROOTS[1]+"/"+name for name in ("go.mod", "tools/go.mod", "mise.toml")} <= reads)
    return complete, unexpected
