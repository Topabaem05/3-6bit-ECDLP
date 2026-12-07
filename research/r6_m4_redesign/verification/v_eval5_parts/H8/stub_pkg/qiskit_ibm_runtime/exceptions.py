class IBMRuntimeError(Exception):
    pass


class IBMInputValueError(ValueError):
    pass


class RuntimeJobFailureError(IBMRuntimeError):
    pass


class RuntimeJobTimeoutError(IBMRuntimeError):
    pass


class RuntimeJobMaxTimeoutError(IBMRuntimeError):
    pass


class RuntimeInvalidStateError(IBMRuntimeError):
    pass
