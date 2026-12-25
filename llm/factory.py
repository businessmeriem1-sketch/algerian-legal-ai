"""Build the configured provider. Settings come from config.py (environment variables); nothing is hardcoded here."""
import config
from llm.mock import MockProvider
from llm.ollama import OllamaProvider

PROVIDERS = {'ollama': OllamaProvider, 'mock': MockProvider}


def create_provider(name=None, **settings):
    name = (name or config.LLM_PROVIDER).strip().lower()
    if name not in PROVIDERS:
        raise ValueError(f'unknown LLM provider {name!r}; choose one of {sorted(PROVIDERS)} (ALAI_LLM_PROVIDER)')
    return PROVIDERS[name](**settings)
