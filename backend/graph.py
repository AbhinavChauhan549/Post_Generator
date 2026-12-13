import os
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import (
    HumanMessage,
    SystemMessage,
    ToolMessage,
    RemoveMessage
)

from langgraph.graph.message import REMOVE_ALL_MESSAGES
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_tavily import TavilySearch
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

load_dotenv()

required_keys = ("GOOGLE_API_KEY", "GROQ_API_KEY", "TAVILY_API_KEY")
missing = [key for key in required_keys if not os.getenv(key)]
if missing:
    raise RuntimeError(f"Missing environment variables: {', '.join(missing)}")

search_tool = TavilySearch(max_results=3)
tools = [search_tool]

writer_llm = ChatGoogleGenerativeAI(
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    google_api_key=os.getenv("GOOGLE_API_KEY"),
)
writer_with_tools = writer_llm.bind_tools(tools)

reviewer_llm = ChatGroq(
    model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
    temperature=0.2,
)

MAX_ATTEMPTS = 3

class State(TypedDict):
    topic: str
    messages: Annotated[list, add_messages]
    draft: str
    review_feedback: str
    is_approved: bool
    attempt: int

WRITER_SYSTEM_PROMPT = """
You are an expert LinkedIn content writer. Write engaging, professional posts.
Use web search when current information, statistics, or trends are relevant.
Address all reviewer feedback when revising a draft.
Requirements:
- Strong hook in the first line.
- One clear, valuable takeaway.
- Short, skimmable paragraphs.
- 150–200 words.
- End with an engaging question or call to action.
- Do not use hashtags.
Return only the post text.
"""

REVIEWER_SYSTEM_PROMPT = """
You are a strict but fair LinkedIn content reviewer.
Evaluate:
1. Strong opening hook.
2. One clear and valuable takeaway.
3. Short, readable paragraphs.
4. 150–200 words.
5. Ends with a question or CTA.
6. Professional but human tone.
7. No hashtags.

The actual word count is supplied separately. Do not reject for length if it is
within 150–200 words. Respond exactly:
VERDICT: APPROVED or REJECTED
FEEDBACK: One short paragraph explaining the decision.
"""

def _message_text(content) -> str:
    """Normalize Gemini/LangChain content blocks into plain text."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(block.get("text", ""))
            elif getattr(block, "type", None) == "text":
                parts.append(getattr(block, "text", ""))
        return "\n".join(parts).strip()
    return str(content).strip()

def writer_node(state: State) -> dict:

    history = state.get("messages", [])

    # Check whether this invocation follows a Tavily response
    continuing_tool_call = (
        bool(history) and isinstance(history[-1], ToolMessage)
    )

    # Case 1: Continue the current Gemini tool-calling conversation
    if continuing_tool_call:

        messages = [
            SystemMessage(content=WRITER_SYSTEM_PROMPT),
            *history
        ]

        response = writer_with_tools.invoke(messages)

        return {
            "messages": [response]
        }

    # Case 2: Start a fresh drafting attempt
    attempt = state.get("attempt", 0)

    if attempt == 0:

        request = (
            f"Write a LinkedIn post about: {state['topic']}. "
            "Search the web first if current information is required."
        )

    else:

        request = (
            f"Rewrite the LinkedIn post about '{state['topic']}'.\n\n"
            f"Previous reviewer feedback:\n"
            f"{state.get('review_feedback', '')}\n\n"
            "Fix all the issues and generate an improved post."
        )

    human_message = HumanMessage(content=request)

    messages = [
        SystemMessage(content=WRITER_SYSTEM_PROMPT),
        human_message
    ]

    response = writer_with_tools.invoke(messages)

    # Clear previous conversation before saving the new attempt
    return {
        "messages": [
            RemoveMessage(id=REMOVE_ALL_MESSAGES),
            human_message,
            response
        ]
    }

def extract_draft_node(state: State) -> dict:
    draft = _message_text(state["messages"][-1].content)
    if not draft:
        raise ValueError("The writer returned an empty draft.")
    return {"draft": draft, "attempt": state.get("attempt", 0) + 1}

def reviewer_node(state: State) -> dict:
    draft = state["draft"]
    word_count = len(draft.split())
    prompt = (
        f"Review this LinkedIn post:\n\n{draft}\n\n"
        f"Actual word count: {word_count}. Required: 150–200 words."
    )
    response = reviewer_llm.invoke([
        SystemMessage(content=REVIEWER_SYSTEM_PROMPT),
        HumanMessage(content=prompt),
    ])
    review_text = _message_text(response.content)
    verdict_section = review_text.upper().split("FEEDBACK:", 1)[0]
    approved = "VERDICT: APPROVED" in verdict_section
    feedback = (
        review_text.split("FEEDBACK:", 1)[1].strip()
        if "FEEDBACK:" in review_text
        else review_text
    )

    # Deterministic guardrails: the reviewer cannot approve a post that
    # violates these measurable requirements.
    deterministic_issues = []
    if not 150 <= word_count <= 200:
        deterministic_issues.append(
            f"Word count is {word_count}; it must be between 150 and 200."
        )
    if "#" in draft:
        deterministic_issues.append("Remove hashtags.")
    if deterministic_issues:
        approved = False
        feedback = " ".join(deterministic_issues + [feedback])

    return {
        "review_feedback": feedback,
        "is_approved": approved,
    }

def route_writer(state: State):
    last_message = state["messages"][-1]
    if getattr(last_message, "tool_calls", None):
        return "tools"
    return "extract_draft"

def route_reviewer(state: State):
    if state["is_approved"] or state["attempt"] >= MAX_ATTEMPTS:
        return END
    return "writer"

builder = StateGraph(State)
builder.add_node("writer", writer_node)
builder.add_node("tools", ToolNode(tools))
builder.add_node("extract_draft", extract_draft_node)
builder.add_node("reviewer", reviewer_node)
builder.add_edge(START, "writer")
builder.add_conditional_edges("writer", route_writer)
builder.add_edge("tools", "writer")
builder.add_edge("extract_draft", "reviewer")
builder.add_conditional_edges("reviewer", route_reviewer)

graph = builder.compile()

def initial_state(topic: str) -> State:
    return {
        "topic": topic,
        "messages": [],
        "draft": "",
        "review_feedback": "",
        "is_approved": False,
        "attempt": 0,
    }
