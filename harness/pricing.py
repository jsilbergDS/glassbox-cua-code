"""Per-token prices for cost tracking.

USD per million tokens, list prices at the time of the reported runs. Anthropic cache
writes are the 5-minute rate (1.25x input). Check against the providers' current
pricing pages before running a large batch.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from harness.model_io import Usage


@dataclass(frozen=True)
class Price:
    input: float
    output: float
    cache_read: float
    cache_write: float

    def cost(self, u: Usage) -> float:
        return (
            u.input_tokens * self.input
            + u.output_tokens * self.output
            + u.cache_read_tokens * self.cache_read
            + u.cache_write_tokens * self.cache_write
        ) / 1_000_000

    def to_dict(self) -> dict[str, float]:
        return asdict(self)


ANTHROPIC_PRICES: dict[str, Price] = {
    "claude-fable-5-1": Price(10.00, 50.00, 0.25, 12.50),
    "claude-opus-5-5": Price(4.00, 20.00, 0.20, 5.00),
    "claude-opus-5": Price(5.00, 25.00, 0.50, 6.25),
    "claude-sonnet-5-5": Price(2.00, 10.00, 0.20, 2.50),
    "claude-haiku-5-5": Price(0.10, 0.50, 0.01, 0.125),
}

# OpenAI list prices, Standard tier, short context (<= 272K input), from
# developers.openai.com/api/docs/pricing. Cache writes are not charged here (cache_write 0); the
# agent loop uses OPENAI_NATIVE_PRICES below.
OPENAI_PRICES: dict[str, Price] = {
    "gpt-6-astra": Price(10.00, 50.00, 1.00, 0.0),
    "gpt-6.1-sol": Price(2.00, 10.00, 0.10, 0.0),
    "gpt-5.6-luna": Price(0.20, 1.20, 0.02, 0.0),
}


# The native OpenAI interface (harness/native_openai_loop.py) reads cache writes from the Responses API
# usage (input_tokens_details.cache_write_tokens), so it charges them: 30-minute writes (the default
# retention for GPT-5.6 and later) at 1.25x input, billed instead of the input rate, not on top
# (developers.openai.com/api/docs/pricing and /guides/prompt-caching).
OPENAI_NATIVE_PRICES: dict[str, Price] = {
    "gpt-6-astra": Price(10.00, 50.00, 1.00, 12.50),
    "gpt-6.1-sol": Price(2.00, 10.00, 0.10, 2.50),
    "gpt-5.6-luna": Price(0.20, 1.20, 0.02, 0.25),
}
