"""Bounded provider-independent informational completion adapters."""
from dataclasses import dataclass
from typing import Protocol
import json, urllib.request
from finsentry.config import get_settings

@dataclass(frozen=True)
class Completion:
    text: str
    provider: str
    external: bool

class Adapter(Protocol):
    provider: str
    external: bool
    def available(self) -> bool: ...
    def complete(self, sanitized_text: str) -> Completion: ...

class DisabledAdapter:
    provider="disabled"; external=False
    def available(self): return False
    def complete(self, sanitized_text): raise RuntimeError("provider disabled")

class FakeAdapter:
    provider="fake"; external=False
    def __init__(self, response="I can explain this general banking concept; verify product-specific terms with your bank."): self.response=response; self.calls=0
    def available(self): return True
    def complete(self, sanitized_text):
        self.calls+=1
        if len(sanitized_text)>2000: raise ValueError("request too long")
        return Completion(self.response,self.provider,False)

class OpenAICompatibleAdapter:
    provider="openai-compatible"; external=True
    def __init__(self): self.cfg=get_settings()
    def available(self): return bool(self.cfg.llm_api_key and self.cfg.llm_base_url and self.cfg.llm_model)
    def complete(self, sanitized_text):
        if not self.available(): raise RuntimeError("provider is not configured")
        payload=json.dumps({"model":self.cfg.llm_model,"messages":[{"role":"system","content":"Answer only general banking education. Never make security, authorization, transaction, or personalized investment decisions. Keep the answer concise."},{"role":"user","content":sanitized_text[:2000]}],"max_tokens":400}).encode()
        req=urllib.request.Request(self.cfg.llm_base_url.rstrip("/")+"/chat/completions",data=payload,headers={"Authorization":"Bearer "+self.cfg.llm_api_key,"Content-Type":"application/json"},method="POST")
        with urllib.request.urlopen(req,timeout=8) as response: data=json.loads(response.read(200000))
        text=data["choices"][0]["message"]["content"]
        if not isinstance(text,str) or not text or len(text)>4000: raise ValueError("invalid provider response")
        return Completion(text,self.provider,True)

def configured_adapter():
    cfg=get_settings()
    return OpenAICompatibleAdapter() if cfg.llm_provider=="openai-compatible" else DisabledAdapter()
