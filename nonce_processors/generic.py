import shlex

from abc import ABC, abstractmethod


class GenericNonceProcessor(ABC):

    @abstractmethod
    def get_parser(self): ...

    @abstractmethod
    def check_nonce(self, predictions, nonce): ...

    def parse_configstr(self, configstr):
        parser = self.get_parser()
        return parser.parse_args(shlex.split(configstr))
