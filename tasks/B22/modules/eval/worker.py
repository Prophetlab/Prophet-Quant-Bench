"""Transport for the two numerical callbacks in main.py."""
import io
import struct
import sys
import numpy as np
from policy_output import validate_output
sys.path.insert(0,'/app/submission')

def run():
    source=sys.stdin.buffer
    output=sys.stdout.buffer
    sys.stdout=sys.stderr
    while header:=source.read(8):
        length=struct.unpack('!Q',header)[0]
        with np.load(io.BytesIO(source.read(length)),allow_pickle=False) as z:
            snap={k:z[k] for k in z.files}
        import main  # The first import takes place inside the timed request.
        forecast = 'input_quantiles' not in snap
        if not forecast:
            q=snap.pop('input_quantiles')
            shape=(len(snap['remaining']),)
            answer=main.allocate(snap,q)
        else:
            shape=(*snap['mean_volume'].shape,3)
            answer=main.forecast(snap)
        result=validate_output(answer,shape,forecast=forecast)
        payload=result.tobytes()
        output.write(struct.pack('!Q',len(payload))+payload)
        output.flush()
if __name__=='__main__':run()
