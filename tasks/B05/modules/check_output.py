"""Validate the two arrays in a submitted exposure prediction."""
import argparse
from io import BytesIO
from pathlib import Path
import stat
import zipfile

import numpy as np
from numpy.lib import format as npy


MAX_BYTES = 8 << 20


class PredictionError(ValueError):
    """A prediction does not satisfy the submitted file contract."""


def read_member(payload, name, expected_codes):
    stream = BytesIO(payload)
    if not payload.startswith(npy.MAGIC_PREFIX):
        raise PredictionError(f"Prediction member {name} must be a NumPy array")
    version = npy.read_magic(stream)
    if version == (1, 0):
        shape, _, dtype = npy.read_array_header_1_0(stream)
    elif version in ((2, 0), (3, 0)):
        # These versions share the length encoding. The permitted primitive
        # Unicode, integer and float dtype descriptors all use ASCII.
        shape, _, dtype = npy.read_array_header_2_0(stream)
    else:
        raise PredictionError(f"Unsupported NumPy array version for {name}")

    if name == "codes" and (dtype.kind != "U" or shape != expected_codes.shape):
        raise PredictionError("Output codes must equal the supplied order")
    if name == "exposure" and (dtype.kind not in "fiu" or shape != expected_codes.shape):
        raise PredictionError("Exposure must be finite real, shape N, absolute value at most 1e6")
    offset = stream.tell()
    if expected_codes.size * dtype.itemsize != len(payload) - offset:
        raise PredictionError(f"Prediction member {name} has an inconsistent data length")
    # Only construct a view after checking its real byte extent and vector shape.
    return np.frombuffer(payload, dtype=dtype, count=expected_codes.size, offset=offset)


def read_prediction(p, codes):
    path = Path(p)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > MAX_BYTES:
        raise PredictionError("Prediction must be a single-link regular file within 8 MiB")

    # File access happens outside the decoder. Service I/O errors propagate.
    payload = path.read_bytes()
    try:
        with zipfile.ZipFile(BytesIO(payload)) as archive:
            members = archive.infolist()
            if len(members) != 2 or sum(member.file_size for member in members) > MAX_BYTES:
                raise PredictionError("Exactly two bounded NPZ arrays required")
            fields = {member.filename.removesuffix(".npy"): member for member in members}
            if fields.keys() != {"codes", "exposure"}:
                raise PredictionError("Output keys must be codes and exposure")
            if any(member.flag_bits & 1 for member in members):
                raise PredictionError("Prediction members must be readable without a password")
            identifiers = read_member(archive.read(fields["codes"]), "codes", codes)
            exposure = read_member(archive.read(fields["exposure"]), "exposure", codes)
    except (PredictionError, MemoryError, ImportError):
        raise
    except NotImplementedError as exc:
        raise PredictionError("Unsupported prediction archive encoding") from exc
    except RuntimeError:
        # A missing compression backend in the verifier is a service fault.
        raise
    except Exception as exc:
        # Only archive/array parsing of bounded, in-memory candidate data.
        raise PredictionError("Malformed prediction archive or NumPy array") from exc

    if not isinstance(identifiers, np.ndarray) or not isinstance(exposure, np.ndarray):
        raise PredictionError("Prediction members must be NumPy arrays")
    if not np.array_equal(identifiers, codes):
        raise PredictionError("Output codes must equal the supplied order")
    if (not np.isfinite(exposure).all() or np.any(exposure < np.float64(-1e6))
            or np.any(exposure > np.float64(1e6))):
        raise PredictionError("Exposure must be finite real, shape N, absolute value at most 1e6")
    return exposure.astype(np.float64)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    with np.load(args.input, allow_pickle=False) as snapshot:
        read_prediction(args.output, snapshot["codes"])
    print("valid output")
