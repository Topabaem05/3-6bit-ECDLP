"""H8 verifier's OWN fake qiskit_ibm_runtime (simulation only; never contacts IBM; never installed).

Instantiated per experiment into <stub dir>/qiskit_ibm_runtime with <stub dir>/control.json and <stub dir>/laws.npz by
the verifier's stubctl.py; only the verifier's subprocess runner puts <stub dir> on sys.path.
Physics: each submitted PUB's own exact noiseless law (_ownsim) is classified (Shor key d, KF, CAL pattern, other) and
replaced by the exact noisy law of the configured setting (kf_gap/stress exact laws, key-indexed), then the configured
fault family is applied, and shots are drawn i.i.d.  Control knobs: see _core.py.
"""
import json as _json
import os as _os

_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_CTL = _json.load(open(_os.path.join(_ROOT, "control.json")))
__version__ = _CTL.get("version", "0.51.0")
if _CTL.get("stub_flag", True):
    __r6_stub__ = True

from .sampler import SamplerV2  # noqa: E402
from .service import QiskitRuntimeService  # noqa: E402
from . import exceptions, fake_provider  # noqa: E402,F401

Sampler = SamplerV2
