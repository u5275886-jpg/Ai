import os
import uuid
import logging
import json
from datetime import datetime
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from database import init_db, get_db, Thread, Message, SessionLocal
from agent import AIAgent, SUPPORTED_MODELS

# Ensure logging configuration
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Initialize database
init_db()

app = FastAPI(title="Supercharged Multi-Model AI Agent Platform")

# CORS config
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Endpoint: Get supported models
@app.get("/api/models")
def get_models():
    return SUPPORTED_MODELS

# Endpoint: Threads CRUD
@app.get("/api/threads")
def list_threads(db: Session = Depends(get_db)):
    threads = db.query(Thread).order_by(Thread.updated_at.desc()).all()
    return [{
        "id": t.id,
        "title": t.title,
        "model": t.model,
        "system_prompt": t.system_prompt,
        "created_at": t.created_at.isoformat(),
        "updated_at": t.updated_at.isoformat()
    } for t in threads]

@app.post("/api/threads")
def create_thread(
    title: str = "New Conversation",
    model: str = "local/numpy-ai",
    system_prompt: str = "You are a helpful, powerful AI Assistant.",
    db: Session = Depends(get_db)
):
    thread_id = str(uuid.uuid4())
    thread = Thread(id=thread_id, title=title, model=model, system_prompt=system_prompt)
    db.add(thread)
    db.commit()
    db.refresh(thread)
    return {
        "id": thread.id,
        "title": thread.title,
        "model": thread.model,
        "system_prompt": thread.system_prompt
    }

@app.delete("/api/threads/{thread_id}")
def delete_thread(thread_id: str, db: Session = Depends(get_db)):
    thread = db.query(Thread).filter(Thread.id == thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")
    db.delete(thread)
    db.commit()
    return {"status": "success", "message": f"Thread {thread_id} deleted."}

# Retrieve thread messages
@app.get("/api/threads/{thread_id}/messages")
def get_thread_messages(thread_id: str, db: Session = Depends(get_db)):
    thread = db.query(Thread).filter(Thread.id == thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")

    messages = db.query(Message).filter(Message.thread_id == thread_id).order_by(Message.created_at.asc()).all()
    return [{
        "id": m.id,
        "role": m.role,
        "content": m.content,
        "tool_call_id": m.tool_call_id,
        "name": m.name,
        "created_at": m.created_at.isoformat()
    } for m in messages]

# Save messages (useful for storing final responses or manual inserts)
@app.post("/api/threads/{thread_id}/messages")
def add_message(
    thread_id: str,
    role: str,
    content: str,
    name: str = None,
    tool_call_id: str = None,
    db: Session = Depends(get_db)
):
    thread = db.query(Thread).filter(Thread.id == thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")

    msg_id = str(uuid.uuid4())
    message = Message(
        id=msg_id,
        thread_id=thread_id,
        role=role,
        content=content,
        name=name,
        tool_call_id=tool_call_id
    )
    db.add(message)

    # Update thread's updated_at timestamp
    thread.updated_at = datetime.utcnow()
    db.commit()

    return {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "name": message.name,
        "tool_call_id": message.tool_call_id
    }

# File uploading
@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    try:
        file_id = str(uuid.uuid4())
        ext = file.filename.split('.')[-1]
        stored_name = f"{file_id}.{ext}"
        target_path = os.path.join(UPLOAD_DIR, stored_name)

        with open(target_path, "wb") as f:
            content = await file.read()
            f.write(content)

        return {
            "status": "success",
            "file_id": file_id,
            "filename": file.filename,
            "filepath": target_path
        }
    except Exception as e:
        logger.error(f"File upload error: {e}")
        raise HTTPException(status_code=500, detail=f"File upload failed: {str(e)}")

# Streaming chat generator (Server Sent Events)
@app.post("/api/chat")
async def chat_stream_endpoint(
    thread_id: str = Form(...),
    message: str = Form(...),
    model: str = Form(None),
    system_prompt: str = Form(None),
    db: Session = Depends(get_db)
):
    # 1. Verify or create thread
    thread = db.query(Thread).filter(Thread.id == thread_id).first()
    if not thread:
        thread = Thread(
            id=thread_id,
            title=message[:30] + "...",
            model=model or "local/numpy-ai",
            system_prompt=system_prompt or "You are a helpful, powerful AI Assistant."
        )
        db.add(thread)
        db.commit()
        db.refresh(thread)
    else:
        # Override thread model/prompt if provided
        if model:
            thread.model = model
        if system_prompt:
            thread.system_prompt = system_prompt

        # If thread has default title, rename it to user's first query
        if thread.title == "New Conversation":
            thread.title = message[:40] + ("..." if len(message) > 40 else "")

        thread.updated_at = datetime.utcnow()
        db.commit()

    # 2. Store the user's message
    user_msg_id = str(uuid.uuid4())
    user_message = Message(
        id=user_msg_id,
        thread_id=thread_id,
        role="user",
        content=message
    )
    db.add(user_message)
    db.commit()

    # 3. Retrieve full chat history
    history = db.query(Message).filter(Message.thread_id == thread_id).order_by(Message.created_at.asc()).all()
    formatted_history = [
        {"role": m.role, "content": m.content, "name": m.name, "tool_call_id": m.tool_call_id}
        for m in history
    ]

    # 4. Instantiate Agent and begin stream response generator
    agent = AIAgent(model_id=thread.model, system_prompt=thread.system_prompt)

    async def event_generator():
        # Keep track of assistant content chunk by chunk
        full_response_accumulated = ""
        current_tool_calls_to_save = [] # track any tool executions we need to record to DB

        # Stream from agent
        async for sse_chunk in agent.chat_stream(formatted_history):
            # Parse response chunks to store assistant's message correctly in DB when finished
            try:
                # data: {"content": "..."} or {"tool_call": ...} or {"tool_result": ...}
                if sse_chunk.startswith("data: "):
                    payload_raw = sse_chunk[6:].strip()
                    if payload_raw:
                        payload_data = json.loads(payload_raw)

                        if "content" in payload_data:
                            full_response_accumulated += payload_data["content"]

                        elif "tool_call" in payload_data:
                            tc = payload_data["tool_call"]
                            current_tool_calls_to_save.append({
                                "role": "assistant",
                                "content": f"Running tool: {tc['name']} with args: {json.dumps(tc['args'])}",
                                "name": tc["name"],
                                "tool_call_id": tc["id"]
                            })

                        elif "tool_result" in payload_data:
                            tr = payload_data["tool_result"]
                            current_tool_calls_to_save.append({
                                "role": "tool",
                                "content": tr["result"],
                                "name": tr["id"],
                                "tool_call_id": tr["id"]
                            })
            except Exception as e:
                logger.error(f"Error tracking SSE chunks: {e}")

            yield sse_chunk

        # Done streaming. Save accumulated assistant message to SQLite
        try:
            db_session = SessionLocal()

            # Save all intermediary tool calls to the database first
            for item in current_tool_calls_to_save:
                db_session.add(Message(
                    id=str(uuid.uuid4()),
                    thread_id=thread_id,
                    role=item["role"],
                    content=item["content"],
                    name=item["name"],
                    tool_call_id=item["tool_call_id"]
                ))

            # Save final assistant text response
            if full_response_accumulated.strip():
                db_session.add(Message(
                    id=str(uuid.uuid4()),
                    thread_id=thread_id,
                    role="assistant",
                    content=full_response_accumulated
                ))

            # Update timestamp
            db_thread = db_session.query(Thread).filter(Thread.id == thread_id).first()
            if db_thread:
                db_thread.updated_at = datetime.utcnow()

            db_session.commit()
            db_session.close()
        except Exception as e:
            logger.error(f"Failed to persist assistant response to SQLite: {e}")

    return StreamingResponse(event_generator(), media_type="text/event-stream")

# Serve UI Static Files
# Serve index.html as homepage
@app.get("/")
def read_root():
    static_index = os.path.join(os.path.dirname(__file__), "static", "index.html")
    if os.path.exists(static_index):
        return FileResponse(static_index)
    return {"message": "AI Agent Backend is running. Frontend assets not found under static/"}

app.mount("/static", StaticFiles(directory="static"), name="static")
