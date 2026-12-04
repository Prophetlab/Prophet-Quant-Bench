"""One unprivileged process per issue session and counterfactual."""
import io
import os
import signal
import shutil
import struct
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
import numpy as np
from shared.portable_replay import JAIL, UID, drop_privileges,install_submission

class CandidateFailure(ValueError):pass

class CallbackBudget:
    """Sum wall time spent exchanging requests with workers across one replay."""
    def __init__(self, seconds=1380):
        self.remaining = seconds
        self.completed = 0

    @contextmanager
    def waiting(self, per_call):
        cumulative = self.remaining <= per_call
        limit = min(per_call, self.remaining)
        reason = (f'Cumulative policy response time exhausted after {self.completed} completed callbacks' if cumulative
                  else 'Policy callback timed out')
        if limit <= 0:
            raise CandidateFailure(reason)

        def expired(signum, frame):
            raise CandidateFailure(reason)

        previous = signal.signal(signal.SIGALRM, expired)
        start = time.monotonic()
        try:
            signal.setitimer(signal.ITIMER_REAL, limit)
            yield
            if time.monotonic() - start >= limit:
                raise CandidateFailure(reason)
            self.completed += 1
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            self.remaining -= time.monotonic() - start
            signal.signal(signal.SIGALRM, previous)


class Connection:
    def __init__(self,proc,log,timeout,budget):
        self.proc,self.log,self.timeout=proc,log,timeout
        self.budget=budget
    def call(self,snap,shape):
        buf=io.BytesIO()
        np.savez(buf,**snap)
        body=buf.getvalue()
        try:
            with self.budget.waiting(self.timeout):
                self.proc.stdin.write(struct.pack('!Q',len(body))+body)
                self.proc.stdin.flush()
                header=self.proc.stdout.read(8)
                length=8*int(np.prod(shape))
                if len(header)!=8 or struct.unpack('!Q',header)[0]!=length:raise BrokenPipeError
                result=self.proc.stdout.read(length)
                if len(result)!=length:raise BrokenPipeError
                return np.frombuffer(result,dtype='<f8').reshape(shape)
        except (BrokenPipeError,ConnectionResetError):
            if self.proc.poll()==-signal.SIGKILL:raise RuntimeError('Worker killed externally')
            self.log.seek(max(0,self.log.seek(0,2)-800))
            raise CandidateFailure('Invalid worker response. '+self.log.read().decode(errors='replace')) from None
    def forecast(self,s):return self.call(s,(*s['mean_volume'].shape,3))
    def allocate(self,s,q):return self.call(dict(s,input_quantiles=q),(len(q),))

@contextmanager
def policy_session(budget,timeout=15):
    scratch=JAIL/'tmp'
    if scratch.exists():shutil.rmtree(scratch)
    scratch.mkdir(mode=0o700);os.chown(scratch,UID,UID)
    env={'PATH':'/usr/local/bin:/usr/bin:/bin','HOME':'/tmp','TMPDIR':'/tmp','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'}
    with tempfile.TemporaryFile() as log:
        proc=subprocess.Popen(['/usr/local/bin/python','-B','/worker.py'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,
                              env=env,start_new_session=True,preexec_fn=drop_privileges)
        try:yield Connection(proc,log,timeout,budget)
        finally:
            try:os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            proc.wait();proc.stdin.close();proc.stdout.close()
