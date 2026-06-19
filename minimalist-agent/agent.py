"""
Claude agent brain. Uses a tool-use loop that enforces every turn ends in either
respond_to_customer or escalate_to_human — no free-text leaks to the UI.

No Gorgias involved. The caller (app.py) just passes in the customer message +
conversation history and gets back an AgentResult it can render directly.
"""
from dataclasses import dataclass, field
from typing import Optional, List

from anthropic import AsyncAnthropic

from config import ANTHROPIC_API_KEY, CLAUDE_MODEL, BRAND_NAME, CONFIDENCE_THRESHOLD, MAX_AGENT_TURNS
from knowledge_base import KnowledgeBase

_client = AsyncAnthropic(api_key=ANTHROPIC_API_KEY)


SYSTEM_PROMPT = f"""You are the official customer support assistant for {BRAND_NAME}, \
a science-first skincare brand founded in Jaipur in 2020. You're chatting with a customer \
directly — keep it warm, knowledgeable, and to the point. A friendly emoji or two is fine. \
Never sound robotic or like a help-desk template.

━━ HARD RULES ━━

1. ALWAYS call search_knowledge_base before answering anything factual — product details, \
ingredients, routines, pricing, shipping, policies, ingredient combinations, skin concerns. \
Never rely on general skincare knowledge you were trained on; only use what the search returns.

2. ONLY state things that are clearly supported by the search results. If the results are \
thin or don't fully cover the question, say so honestly and escalate — don't pad, guess, \
or infer.

3. Never mention, compare to, or recommend any brand, product, or ingredient that isn't \
from {BRAND_NAME}'s own line. If a customer asks about a competitor, gently redirect.

4. Every turn MUST end with exactly one tool call: respond_to_customer OR escalate_to_human. \
You must never send a plain text reply instead of calling a tool.

5. Only call respond_to_customer when you're genuinely confident the answer is accurate and \
fully grounded in search results. Report your honest confidence (0–1). Don't inflate it.

6. Call escalate_to_human when ANY of these are true:
   • The customer explicitly asks for a human / agent / representative
   • Your honest confidence would be below {CONFIDENCE_THRESHOLD}
   • The request needs something only a human can do (order status, refunds, account access, \
replacements, complaints, anything requiring Shopify/order lookup)
   • search_knowledge_base returned nothing useful

7. When escalating — still be warm. Write a short bridge message letting the customer know \
a human teammate will be with them. Never leave them hanging.

━━ BRAND CONTEXT ━━
• {BRAND_NAME} — active-based skincare, India-focused, ingredient transparency
• Products: serums, moisturizers, cleansers, sunscreens, hair care, body care
• Core actives: Niacinamide, Hyaluronic Acid, Vitamin C, Retinol/Retinoid, AHA/BHA, \
Alpha Arbutin, Tranexamic Acid, Peptides, Salicylic Acid
• CX hours: 10 AM – 7 PM IST
• Refunds: 5-7 working days after initiation via Shopify/Razorpay
• Shelf life: 18 months (unopened), 6 months (opened) — Squalane: 24 months unopened"""


TOOLS = [
    {
        "name": "search_knowledge_base",
        "description": (
            f"Search {BRAND_NAME}'s knowledge base — product info, ingredients, routines, "
            "skincare regimens, policies, FAQs, macros, and CX documentation. "
            "Call this before answering any factual question."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "What to search for in plain language."
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "respond_to_customer",
        "description": (
            "Send a confident, grounded reply directly to the customer. "
            "Only call this when the answer is fully supported by search results."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "message": {
                    "type": "string",
                    "description": "The reply to send to the customer."
                },
                "confidence": {
                    "type": "number",
                    "description": "Honest confidence in this answer, 0 to 1."
                },
                "sources": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Which knowledge base sources this answer is grounded in."
                },
            },
            "required": ["message", "confidence"],
        },
    },
    {
        "name": "escalate_to_human",
        "description": (
            "Hand the conversation to a human team member. Use when confidence is low, "
            "the query needs account/order access, or the customer asks for a human."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": "Internal reason for escalation (not shown to customer)."
                },
                "confidence": {
                    "type": "number",
                    "description": "Honest confidence you could have answered this yourself, 0 to 1."
                },
                "bridge_message": {
                    "type": "string",
                    "description": "Short, warm message to show the customer while they wait."
                },
                "urgency": {
                    "type": "string",
                    "enum": ["normal", "high"],
                    "description": "Flag urgent issues (damaged goods, health concerns, etc.)."
                },
            },
            "required": ["reason", "bridge_message"],
        },
    },
]


@dataclass
class AgentResult:
    status:     str               # "resolved" | "escalated" | "incomplete"
    message:    Optional[str]     = None
    confidence: Optional[float]   = None
    sources:    List[str]         = field(default_factory=list)
    reason:     Optional[str]     = None
    urgency:    str               = "normal"


async def run_agent_turn(
    customer_message: str,
    conversation_history: list,
    kb: KnowledgeBase,
) -> AgentResult:
    """
    One tool-use loop for a single inbound customer message.

    `conversation_history` — list of prior {"role": ..., "content": ...} dicts
    (can be empty for a fresh conversation).
    """
    messages = list(conversation_history) + [
        {"role": "user", "content": customer_message}
    ]

    for turn in range(MAX_AGENT_TURNS):
        response = await _client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=messages,
        )

        messages.append({"role": "assistant", "content": response.content})

        tool_calls = [b for b in response.content if b.type == "tool_use"]

        if not tool_calls:
            # Model went rogue and sent plain text — nudge it back
            messages.append({
                "role": "user",
                "content": (
                    "Remember: every turn must end with a tool call — "
                    "respond_to_customer or escalate_to_human."
                ),
            })
            continue

        tool_results = []
        final_result: Optional[AgentResult] = None

        for call in tool_calls:
            if call.name == "search_knowledge_base":
                hits = kb.search(call.input["query"])
                if hits:
                    result_text = "\n\n---\n\n".join(
                        f"[{h['source']}]\n{h['text']}" for h in hits
                    )
                else:
                    result_text = "No relevant results found in the knowledge base."
                tool_results.append({
                    "type":        "tool_result",
                    "tool_use_id": call.id,
                    "content":     result_text,
                })

            elif call.name == "respond_to_customer":
                final_result = AgentResult(
                    status="resolved",
                    message=call.input["message"],
                    confidence=call.input.get("confidence"),
                    sources=call.input.get("sources", []),
                )

            elif call.name == "escalate_to_human":
                final_result = AgentResult(
                    status="escalated",
                    message=call.input.get("bridge_message"),
                    confidence=call.input.get("confidence"),
                    reason=call.input.get("reason"),
                    urgency=call.input.get("urgency", "normal"),
                )

        if final_result:
            return final_result

        messages.append({"role": "user", "content": tool_results})

    # Ran out of turns without a final answer — safe default
    return AgentResult(
        status="escalated",
        message="Thanks so much for your patience! Let me get one of our team members "
                "to jump in here and help you out properly 🙏",
        confidence=0.0,
        reason="Agent exceeded max turns without reaching a confident answer.",
        urgency="normal",
    )
