"""The provider interface. A provider only turns a prompt into text: retrieval, prompting and validation live in rag/."""
from abc import ABC, abstractmethod

READY = 'ready'


class LLMError(RuntimeError):
    """A generation failure. `code` is stable and safe to show or log."""
    code = 'provider_error'


class ProviderUnavailableError(LLMError):
    code = 'provider_unavailable'


class ModelNotFoundError(LLMError):
    code = 'model_not_found'


class ProviderTimeoutError(LLMError):
    code = 'provider_timeout'


class ProviderResponseError(LLMError):
    code = 'bad_response'


class LLMProvider(ABC):
    name = 'base'

    def __init__(self, model=''):
        self.model = model

    @abstractmethod
    def status(self):
        """READY, or a short reason string. Must not raise."""

    @abstractmethod
    def generate(self, prompt, system):
        """Return the model's text, or raise LLMError. Must never substitute text of its own."""

    def models(self):
        """Models available to this provider; None if the provider cannot be reached."""
        return []
