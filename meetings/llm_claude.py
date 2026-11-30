"""OPTIONAL and PAID: the same job done by a large language model (Claude, Anthropic API).

I did NOT run this file. It needs an Anthropic API key, and every call is billed.
It is here to show how I would compare a small free model (FOMC-RoBERTa, 355M
parameters, reads one sentence at a time) with a frontier LLM that reads the whole
statement and explains its answer.

How to switch it on (if you have a key and accept to pay):
    pip install anthropic
    export ANTHROPIC_API_KEY=...
    python -c "from meetings.llm_claude import *; print(estimate_cost(docs))"   # check the bill first
    then call send_batch(docs, really_pay=True)

Cost (prices of November 2026, Batch API = half price):
    Claude Opus 5.5  : $4 / million input tokens, $20 / million output tokens -> ~$2 / $10 in batch
    Claude Haiku 5.5 : $0.10 / $0.50 -> ~$0.05 / $0.25 in batch
    estimate_cost(): 417 statements since 2004 -> about $6 with Opus, $0.15 with Haiku
                     + minutes and accounts (697 texts) -> about $14 with Opus, $0.35 with Haiku
"""
import json
import os

MODEL = "claude-opus-5-5"

PROMPT = """You are a rates strategist. Read this {bank} monetary policy text from {date}.
Give the tone of the text for future policy rates, from -1 (very dovish: cuts coming)
to +1 (very hawkish: hikes coming), 0 = neutral. Then quote the one sentence that
matters most for the market, and explain your score in one line.

TEXT:
{text}"""

SCHEMA = {
    "type": "object",
    "properties": {
        "tone": {"type": "number"},
        "key_sentence": {"type": "string"},
        "reason": {"type": "string"},
    },
    "required": ["tone", "key_sentence", "reason"],
    "additionalProperties": False,
}

PRICE = {"claude-opus-5-5": (4.0, 20.0), "claude-haiku-5-5": (0.10, 0.50)}  # $ per million tokens


def estimate_cost(docs, model=MODEL, output_tokens=300):
    """Rough bill before sending anything: 1 token ~ 4 characters, batch = 50% off.
    Opus 5.5 always thinks a little before answering, so I count generous output tokens."""
    p_in, p_out = PRICE[model]
    tokens_in = docs["text"].str.len().sum() / 4 + 150 * len(docs)
    tokens_out = output_tokens * len(docs)
    return round(0.5 * (tokens_in * p_in + tokens_out * p_out) / 1e6, 2)


def send_batch(docs, model=MODEL, really_pay=False):
    """Send one request per text to the Message Batches API. Returns the batch id."""
    if not really_pay or not os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError("Paid option: set ANTHROPIC_API_KEY and call with really_pay=True. "
                           f"Expected bill: ~${estimate_cost(docs, model)}")
    import anthropic
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request

    client = anthropic.Anthropic()
    requests = [
        Request(custom_id=f"doc-{row.doc_id}",
                params=MessageCreateParamsNonStreaming(
                    model=model,
                    max_tokens=2000,
                    output_config={"effort": "low",
                                   "format": {"type": "json_schema", "schema": SCHEMA}},
                    messages=[{"role": "user", "content": PROMPT.format(
                        bank=row.bank, date=f"{row.date:%d %B %Y}", text=row.text[:60000])}]))
        for row in docs.itertuples()
    ]
    batch = client.messages.batches.create(requests=requests)
    print("batch sent:", batch.id, "- results within 24h, usually under 1h")
    return batch.id


def read_batch(batch_id):
    """When the batch is finished, return {doc_id: {tone, key_sentence, reason}}."""
    import anthropic
    client = anthropic.Anthropic()
    if client.messages.batches.retrieve(batch_id).processing_status != "ended":
        print("not finished yet")
        return None
    out = {}
    for res in client.messages.batches.results(batch_id):
        if res.result.type != "succeeded" or res.result.message.stop_reason == "refusal":
            continue
        text = next(b.text for b in res.result.message.content if b.type == "text")
        out[int(res.custom_id.split("-")[1])] = json.loads(text)
    return out
