import shlex

from abc import ABC, abstractmethod


class GenericSliceProcessor(ABC):

    @abstractmethod
    def get_parser(self): ...

    @abstractmethod
    def preprocess_trace(self, trace, samplerate=None): ...

    @abstractmethod
    def get_slices(self, trace_for_slicing, old_slices): ...

    @abstractmethod
    def align_slice(self, trace_for_guessing, trace_for_slicing): ...

    def parse_configstr(self, configstr):
        parser = self.get_parser()
        return parser.parse_args(shlex.split(configstr))
