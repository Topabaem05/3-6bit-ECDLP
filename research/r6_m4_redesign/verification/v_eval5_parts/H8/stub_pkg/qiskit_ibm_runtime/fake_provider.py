from . import _core


class FakeKingston:
    def __new__(cls):
        return _core.backend("fake_kingston", local=True)


class FakeFez:
    def __new__(cls):
        return _core.backend("fake_fez", local=True)
