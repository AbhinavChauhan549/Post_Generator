import json
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from graph import graph, initial_state

app = FastAPI(title="LinkedIn Post Generator API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class GenerateRequest(BaseModel):
    topic: str = Field(min_length=2, max_length=500)

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.post("/api/generate")
def generate_post(payload: GenerateRequest):
    topic = payload.topic.strip()
    if not topic:
        raise HTTPException(status_code=422, detail="Topic cannot be empty.")
    try:
        result = graph.invoke(initial_state(topic))
        return {
            "topic": topic,
            "draft": result.get("draft", ""),
            "approved": result.get("is_approved", False),
            "attempts": result.get("attempt", 0),
            "feedback": result.get("review_feedback", ""),
        }
    except Exception as exc:
        # Keep provider details in server logs; return a useful generic message.
        print(f"Generation failed: {exc}")
        raise HTTPException(
            status_code=500,
            detail="Post generation failed. Check the backend terminal and API limits.",
        )

@app.post("/api/generate/stream")
def generate_post_stream(payload: GenerateRequest):
    topic = payload.topic.strip()
    if not topic:
        raise HTTPException(status_code=422, detail="Topic cannot be empty.")

    def event_stream():
        try:
            last_state: dict[str, Any] = {}
            for state in graph.stream(initial_state(topic), stream_mode="values"):
                last_state = state
                data = {
                    "topic": topic,
                    "draft": state.get("draft", ""),
                    "approved": state.get("is_approved", False),
                    "attempts": state.get("attempt", 0),
                    "feedback": state.get("review_feedback", ""),
                }
                yield f"data: {json.dumps({'type': 'progress', **data})}\n\n"

            final_data = {
                "topic": topic,
                "draft": last_state.get("draft", ""),
                "approved": last_state.get("is_approved", False),
                "attempts": last_state.get("attempt", 0),
                "feedback": last_state.get("review_feedback", ""),
            }
            yield f"data: {json.dumps({'type': 'complete', **final_data})}\n\n"
        except Exception as exc:
            print(f"Streaming generation failed: {exc}")
            yield f"data: {json.dumps({'type': 'error', 'message': 'Generation failed. Check backend logs and provider limits.'})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
