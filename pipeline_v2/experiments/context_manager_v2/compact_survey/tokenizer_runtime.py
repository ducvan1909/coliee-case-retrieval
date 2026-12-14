"""Adapter to the inherited controller tokenizer; no loading or provider calls."""
from types import SimpleNamespace
import json

class RuntimeTokenizer:
    def __init__(self, count, embedding_budget=None):
        self.count = count
        self._embedding_budget = embedding_budget
        self.caps = SimpleNamespace(embedding_max_tokens=448)
    def count_raw_tokens(self, text):
        return self.count(text.encode('utf-8'))
    def count_user_prompt_tokens(self, text):
        return self.count_raw_tokens(text)
    def count_json_tokens(self, value, mode='compact'):
        return self.count_raw_tokens(json.dumps(value,ensure_ascii=False,separators=(',',':')))
    def chat_template_overhead_tokens(self, **kwargs):
        return 0
    def embedding_query_budget(self, text):
        if self._embedding_budget is not None:
            return self._embedding_budget(text)
        n = self.count_raw_tokens(text)
        return {'input_tokens':n,'max_tokens':448,'accepted':n<=448}
OfflineTokenizerRuntime = RuntimeTokenizer
