"""Deterministic provider for tests and offline demos: no network, no model files."""
import re
from llm.base import LLMProvider, READY

_FIRST = re.compile(r'^\[E1\][^\n]*\n([^\n]+)', re.M)


class MockProvider(LLMProvider):
    name = 'mock'

    def __init__(self, response=None, model='mock', status=READY, error=None):
        """response: str, or callable(prompt, system) -> str. Default: quote the first evidence line, cited.
        error: exception raised by generate()."""
        super().__init__(model)
        self.response, self._status, self.error = response, status, error
        self.calls = []

    def status(self):
        return self._status

    def models(self):
        return [self.model]

    def generate(self, prompt, system):
        self.calls.append((prompt, system))
        if self.error:
            raise self.error
        if callable(self.response):
            return self.response(prompt, system)
        if self.response is not None:
            return self.response
        m = _FIRST.search(prompt)
        return f'« {m.group(1)[:200].strip()} » [E1]' if m else ''
