"""Ollama adapter (HTTP API). Never pulls a model: a missing model is reported, not downloaded."""
import re
import requests
import config
from llm.base import (LLMProvider, ProviderUnavailableError, ModelNotFoundError, ProviderTimeoutError,
                      ProviderResponseError, READY)

_THINK = re.compile(r'^\s*<think>.*?</think>', re.S)     # some reasoning models inline their scratch work


class OllamaProvider(LLMProvider):
    name = 'ollama'

    def __init__(self, url=None, model=None, timeout=None, temperature=None, num_ctx=None, max_tokens=None):
        super().__init__(config.LLM_MODEL if model is None else model)
        self.url = (url or config.OLLAMA_URL).rstrip('/')
        self.timeout = config.LLM_TIMEOUT if timeout is None else timeout
        self.temperature = config.LLM_TEMPERATURE if temperature is None else temperature
        self.num_ctx = config.LLM_NUM_CTX if num_ctx is None else num_ctx
        self.max_tokens = config.LLM_MAX_TOKENS if max_tokens is None else max_tokens

    def models(self):
        try:
            r = requests.get(self.url + '/api/tags', timeout=3)
            r.raise_for_status()
            return [m['name'] for m in r.json().get('models', [])]
        except Exception:
            return None

    def status(self):
        ms = self.models()
        if ms is None:
            return 'ollama_server_unreachable'
        if not self.model:
            return 'no_model_configured' if ms else 'no_models_installed'
        # an untagged name means ':latest' to Ollama, so another tag of the same model is not enough
        wanted = self.model if ':' in self.model else self.model + ':latest'
        return READY if self.model in ms or wanted in ms else 'model_not_installed'

    def generate(self, prompt, system):
        if not self.model:
            raise ModelNotFoundError('no model configured (set ALAI_LLM_MODEL)')
        options = {'temperature': self.temperature, 'num_ctx': self.num_ctx}
        if self.max_tokens:
            options['num_predict'] = self.max_tokens
        try:
            r = requests.post(self.url + '/api/generate', timeout=self.timeout, json={
                'model': self.model, 'prompt': prompt, 'system': system, 'stream': False, 'options': options})
        except requests.Timeout as e:
            raise ProviderTimeoutError(f'no answer from Ollama within {self.timeout} s') from e
        except requests.RequestException as e:
            raise ProviderUnavailableError(f'Ollama server unreachable at {self.url}') from e
        if r.status_code == 404:
            raise ModelNotFoundError(f'model {self.model!r} is not installed in Ollama')
        if r.status_code != 200:
            raise ProviderResponseError(f'Ollama returned HTTP {r.status_code}')
        try:
            data = r.json()
            text = data['response']
        except (ValueError, KeyError, TypeError) as e:
            raise ProviderResponseError('Ollama returned a malformed response') from e
        if not isinstance(text, str):
            raise ProviderResponseError('Ollama returned a non-text response')
        if data.get('done_reason') == 'length':
            raise ProviderResponseError('answer was cut off at the token limit')
        if data.get('prompt_eval_count', 0) >= self.num_ctx:
            raise ProviderResponseError('prompt filled the context window; evidence may have been dropped')
        return _THINK.sub('', text).strip()
