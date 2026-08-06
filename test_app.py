import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base, get_db
from main import app
from tools import calculate, execute_tool

# Setup test DB
TEST_DATABASE_URL = "sqlite:///./test_ai_agent.db"
engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    if os.path.exists("./test_ai_agent.db"):
        os.remove("./test_ai_agent.db")

@pytest.fixture
def db_session():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

# Override FastAPI dependency
def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)

# Test 1: Math Tools Validation
def test_math_tool():
    res1 = calculate("2 + 2 * 3")
    assert res1 == "8"

    res2 = calculate("sin(pi/2)")
    assert float(res2) == pytest.approx(1.0)

    # Secure validation
    res_unsafe = calculate("import os; os.system('ls')")
    assert "Error" in res_unsafe

# Test 2: Tools Execution Router
def test_execute_tool():
    res = execute_tool("calculate", {"expression": "pow(3, 2)"})
    assert res == "9.0"

# Test 3: API Endpoint Models Retrieval
def test_get_models():
    response = client.get("/api/models")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert any(m["id"] == "openai/gpt-4o-mini" for m in data)
    assert any(m["id"] == "local/priya-ai" for m in data)


# Test 5: Priya API chat endpoints
def test_priya_ai_streaming_integration():
    response = client.post(
        "/api/chat",
        data={
            "thread_id": "test_priya_thread",
            "message": "Priya, write a python program",
            "model": "local/priya-ai",
            "system_prompt": "You are Priya"
        }
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]

# Test 4: Threads Lifecycle Endpoints
def test_thread_lifecycle():
    # Create Thread
    response = client.post("/api/threads?title=TestThread&model=openai/gpt-4o&system_prompt=Be+nice")
    assert response.status_code == 200
    thread = response.json()
    thread_id = thread["id"]
    assert thread["title"] == "TestThread"
    assert thread["model"] == "openai/gpt-4o"

    # List Threads
    response = client.get("/api/threads")
    assert response.status_code == 200
    threads = response.json()
    assert any(t["id"] == thread_id for t in threads)

    # Post User Message
    response = client.post(f"/api/threads/{thread_id}/messages?role=user&content=Hello+Test")
    assert response.status_code == 200
    msg = response.json()
    assert msg["role"] == "user"
    assert msg["content"] == "Hello Test"

    # Fetch Messages
    response = client.get(f"/api/threads/{thread_id}/messages")
    assert response.status_code == 200
    msgs = response.json()
    assert len(msgs) == 1
    assert msgs[0]["content"] == "Hello Test"

    # Delete Thread
    response = client.delete(f"/api/threads/{thread_id}")
    assert response.status_code == 200

    response = client.get(f"/api/threads")
    assert not any(t["id"] == thread_id for t in response.json())
