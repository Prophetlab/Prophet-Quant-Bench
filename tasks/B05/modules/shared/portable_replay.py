"""Run a submission in a fresh view of an offline verifier image's unprivileged chroot."""
import ctypes
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import tempfile
import time

JAIL = Path("/opt/replay-sandbox")
UID = 65534
INVOCATION_SECONDS = 120


class EvaluationDeadline(ValueError):
    """The submitted replay exhausted the cumulative evaluation budget."""


def remaining_seconds(deadline):
    if deadline is None:
        return float("inf")
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise EvaluationDeadline("Cumulative evaluation time budget exhausted")
    return remaining


def wait_for_candidate(proc, deadline):
    remaining = remaining_seconds(deadline)
    try:
        return proc.wait(timeout=min(INVOCATION_SECONDS, remaining))
    except subprocess.TimeoutExpired as exc:
        if remaining <= INVOCATION_SECONDS:
            raise EvaluationDeadline("Cumulative evaluation time budget exhausted") from exc
        raise ValueError(f"Candidate exceeded {INVOCATION_SECONDS} seconds") from exc


def drop_privileges():
    # Keep descendants in our process group and prohibit network / IPC outside the replay.
    lib = ctypes.CDLL("libseccomp.so.2", use_errno=True)
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p,ctypes.c_uint32,ctypes.c_int,ctypes.c_uint]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    policy = lib.seccomp_init(0x7fff0000)
    if not policy:
        raise RuntimeError("seccomp_init failed")
    for name in ("setsid","setpgid","socket","socketpair","ptrace","unshare","setns","mount","umount2",
                 "bpf","keyctl","add_key","request_key","process_vm_readv","process_vm_writev","pidfd_getfd","io_uring_setup","msgget","shmget","semget"):
        nr = lib.seccomp_syscall_resolve_name(name.encode())
        if nr >= 0 and lib.seccomp_rule_add(policy,0x00050001,nr,0):
            raise RuntimeError("seccomp setup failed")
    libc = ctypes.CDLL(None,use_errno=True)
    os.chroot(JAIL)
    os.chdir("/app/submission")
    os.setgroups([])
    os.setgid(UID)
    os.setuid(UID)
    if libc.prctl(38,1,0,0,0) or lib.seccomp_load(policy):
        raise RuntimeError("Failed to confine replay")
    lib.seccomp_release(policy)
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_NPROC,(96,96))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))


def install_submission(source):
    (JAIL/'app/.dev-fit').unlink(missing_ok=True)
    from .submission_contract import require_submission
    require_submission(source)
    dest = JAIL/"app/submission"
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(mode=0o755)
    total = 0
    for f in Path(source).rglob("*"):
        if f.is_symlink():
            raise ValueError("Submission contains a link")
        target = dest / f.relative_to(source)
        if f.is_dir():
            target.mkdir(exist_ok=True)
            target.chmod(0o755)
        elif f.is_file() and f.stat().st_nlink == 1:
            total += f.stat().st_size
            if total > 256<<20:
                raise ValueError("Submission exceeds 256 MiB")
            shutil.copyfile(f,target)
            target.chmod(0o444)
        else:
            raise ValueError("Submission contains a nonregular or linked file")


def portable_candidate(submission, snap, output, job, *, deadline=None):
    if Path(submission).name=="public_validation" and not (JAIL/"app/.dev-fit").exists():
        install_submission(submission);(JAIL/"app/.dev-fit").touch()
    for name in ("tmp","output","input"):
        area = JAIL/name
        if area.exists():
            shutil.rmtree(area)
        area.mkdir(mode=0o755)
        if name!="input":
            os.chown(area,UID,UID)
            area.chmod(0o700)
    source = JAIL/"input/snapshot.npz"
    shutil.copyfile(snap,source)
    source.chmod(0o444)
    env = {"PATH":"/usr/local/bin:/usr/bin:/bin","HOME":"/tmp","TMPDIR":"/tmp",
           "OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1","PYTHONDONTWRITEBYTECODE":"1"}
    cmd=["/usr/local/bin/python","main.py","--input","/input/snapshot.npz","--output","/output/prediction.npz"]
    with tempfile.TemporaryFile() as err:
        remaining_seconds(deadline)
        proc=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=err,stdin=subprocess.DEVNULL,
                              start_new_session=True,preexec_fn=drop_privileges,env=env)
        try:
            code=wait_for_candidate(proc,deadline)
        finally:
            try:os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            proc.wait()
        if code==-signal.SIGKILL:
            raise RuntimeError("Candidate killed without a recorded timeout; inspect verifier resource events")
        if code:
            err.seek(max(0,err.seek(0,2)-1200))
            raise ValueError(f"Candidate exit {code}: "+err.read().decode(errors="replace"))
    # Check type, link count and both compressed and plain bounds before copying.
    result = JAIL/"output/prediction.npz"
    import stat
    try:
        st=result.lstat()
    except FileNotFoundError as exc:
        raise ValueError("Candidate did not write prediction.npz") from exc
    if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size>8<<20:
        raise ValueError("Prediction must be one regular NPZ within 8 MiB")
    shutil.copyfile(result,output)
