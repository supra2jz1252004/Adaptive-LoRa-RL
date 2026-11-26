"""Reuse exact Phase6 cache with an independent Phase6B TEST selection gate."""
from Application.Learning.tapes import TapeBank as QBank, CachedEpisode
from .protocol import ROOT

class TapeBank(QBank):
    def __init__(self,root=ROOT,*,test_authorization=None):
        super().__init__(root)  # Prior Phase5 hashes and saved tapes, TEST locked.
        if test_authorization is not None:
            from .persistence import validate_selection_receipt
            self.test_authorization=validate_selection_receipt(test_authorization,root)
