"""Explicit evaluation transport: one shared $5 ledger, no retry or fallback."""
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
from decimal import Decimal, ROUND_CEILING
import math
import os

from eval.judge_live import Budget
from harness import runtime
from harness.backends import from_openai_response, to_openai_messages, to_openai_tools
from harness.client import BudgetExceeded
from harness.pricing import PriceSheet


_admission = ContextVar('paid_evaluation_admission', default=None)


@contextmanager
def admitted_pilot(budget, arm, price_path, price_hash):
    token = _admission.set((budget, arm, price_path, price_hash))
    try:
        yield
    finally:
        _admission.reset(token)


class BudgetedBackend:
    free = False
    # Verified December 8 against the official model page in pricing.yaml.
    context = 128_000
    models = {'gpt-4o-mini': {'gpt-4o-mini', 'gpt-4o-mini-2024-07-18'},
              'gpt-4o-mini-2024-07-18': {'gpt-4o-mini-2024-07-18'},
              'gpt-4o-2024-11-20': {'gpt-4o-2024-11-20'}}
    served_models = set().union(*models.values())

    def __init__(self, settings, *, budget=None, send=None):
        if (settings.provider != 'openai-compatible' or settings.model not in self.models
                or settings.base_url not in (None, 'https://api.openai.com/v1')
                or settings.api_key_env not in (None, 'OPENAI_API_KEY')
                or settings.fallbacks is not None or settings.effort is not None
                or type(settings.max_tokens) is not int or not 1 <= settings.max_tokens <= 16_384):
            raise ValueError('live evaluation requires verified GPT-4o settings without fallbacks')
        self.served_models = self.models[settings.model]
        self.admission = _admission.get() if budget is None else None
        if budget is None and self.admission is None:
            raise ValueError('use the committed pilot command for paid evaluation')
        price_path = self.admission[2] if self.admission else None
        price = PriceSheet(price_path).find(settings.model)
        if price is None:
            raise ValueError('live evaluation needs a verified price row')
        rates = [price.input, price.output, price.cache_read, price.cache_write_5m, price.cache_write_1h]
        if any(not math.isfinite(v) or v <= 0 for v in rates) or not price.source or not price.read:
            raise ValueError('live evaluation needs verified positive prices')
        # Standard is requested; reserve double rates plus 10% regional headroom.
        self.input_rate = max(Decimal(str(v)) for v in rates[:1] + rates[2:]) * Decimal('2.2')
        self.output_rate = Decimal(str(price.output)) * Decimal('2.2')
        self.pricing_read = str(price.read)
        self.settings, self.budget, self.send = settings, budget if budget is not None else self.admission[0], send
        self.calls = 0

    def charge(self, prompt, output):
        return int((prompt * self.input_rate + output * self.output_rate).to_integral_value(rounding=ROUND_CEILING))

    def _transport(self):
        if self.send is None:
            import openai
            key = os.environ.get('OPENAI_API_KEY')
            if not key or any(not 33 <= ord(c) <= 126 for c in key):
                raise ValueError('configure OPENAI_API_KEY locally before live evaluation')
            client = openai.OpenAI(api_key=key, base_url='https://api.openai.com/v1', max_retries=0, timeout=60)
            self.send = lambda **kw: client.chat.completions.create(**kw).model_dump(exclude_unset=True)
        return self.send

    def create(self, *, system, messages, tools):
        scope = runtime.current_run()
        if scope is None:
            raise ValueError('budgeted evaluation requires an isolated harness run')
        if self.admission and (scope.arm != self.admission[1] or
                hashlib.sha256(self.admission[2].read_bytes()).hexdigest() != self.admission[3]):
            raise ValueError('paid evaluation arm or frozen prices changed')
        if self.budget.summary()['pending_usd']:
            raise BudgetExceeded('uncertain shared charge; reconcile the ledger before continuing')
        params = {'model': self.settings.model, 'messages': to_openai_messages(system, messages),
                  'max_completion_tokens': self.settings.max_tokens, 'service_tier': 'default'}
        converted = to_openai_tools(tools)
        if converted:
            params['tools'] = converted
        send = self._transport()
        # Unique run and call identities prevent cached answers replacing independent sweeps.
        request = {'purpose': 'agent-evaluation', 'run_id': scope.run_id, 'call': self.calls, 'params': params,
                   'pricing_read': self.pricing_read, 'input_ceiling': str(self.input_rate),
                   'output_ceiling': str(self.output_rate)}
        try:
            token = self.budget.reserve(self.charge(self.context, self.settings.max_tokens), request)
        except ValueError:
            raise BudgetExceeded('shared evaluation budget cannot reserve this call') from None
        try:
            data = send(**params)
            if data.get('model') not in self.served_models or data.get('service_tier', 'default') != 'default':
                raise ValueError('unverified provider model or service tier')
            usage = data['usage']
            prompt, output, total = (usage[k] for k in ('prompt_tokens', 'completion_tokens', 'total_tokens'))
            detail = usage.get('prompt_tokens_details') or {}
            cached = detail.get('cached_tokens') if detail.get('cached_tokens') is not None else 0
            if (any(type(v) is not int or v < 0 for v in (prompt, output, total, cached))
                    or not prompt or not output or total != prompt + output or cached > prompt
                    or prompt > self.context or output > self.settings.max_tokens):
                raise ValueError('usage cannot be safely priced')
            result = from_openai_response(data, self.settings.model)
            self.budget.settle(token, self.charge(prompt, output), {'data': data})
            self.calls += 1
            return result
        except Exception as exc:
            # Preserve the full hold and do not leak provider/credential error text.
            raise BudgetExceeded(f'live evaluation stopped ({type(exc).__name__}); reconcile the shared ledger') from None
