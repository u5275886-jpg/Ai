import pytest
import numpy as np
from local_ai import NumPyTFIDF, QLoRALayer, generate_response_stream, clean_and_tokenize

def test_clean_and_tokenize():
    text = "Hello, World! This is a test."
    tokens = clean_and_tokenize(text)
    assert tokens == ["hello", "world", "this", "is", "a", "test"]

def test_numpy_tfidf():
    docs = [
        "Jules is an extremely skilled software engineer",
        "The model is fully local and runs on NumPy",
        "No API key is required for local running"
    ]

    tfidf = NumPyTFIDF()
    vectors = tfidf.fit_transform(docs)

    assert vectors.shape[0] == 3
    assert len(tfidf.vocab) > 0

    # Transform new query
    query = "software engineer Jules"
    q_vec = tfidf.transform(query)

    assert q_vec.shape[0] == len(tfidf.vocab)

    # Cosine similarities
    sims = tfidf.cosine_similarity(q_vec)
    assert sims.shape[0] == 3
    # The first document contains 'Jules', 'software', 'engineer' so similarity should be highest with doc 0
    assert np.argmax(sims) == 0

def test_qlora_layer():
    vocab_size = 50
    hidden_dim = 5
    layer = QLoRALayer(vocab_size=vocab_size, hidden_dim=hidden_dim, rank=4, alpha=8.0)

    # Test quantization / dequantization simulation
    q_weight, scale, w_min = layer.quantize_to_4bit(layer.fp_weight)
    assert q_weight.shape == (vocab_size, hidden_dim)
    assert q_weight.min() >= -8
    assert q_weight.max() <= 7

    dequant = layer.dequantize()
    assert dequant.shape == (vocab_size, hidden_dim)

    # Test forward pass
    X = np.random.randn(vocab_size)
    out = layer.forward(X)
    assert out.shape == (hidden_dim,)

    # Test training step (backpropagation)
    target = np.array([1.0, 0.0, 0.0, 0.0, 0.0])
    initial_A = layer.lora_A.copy()
    initial_B = layer.lora_B.copy()

    loss = layer.train_step(X, target, lr=0.1)
    assert isinstance(loss, float)

    # Trainable parameters should update (be changed)
    assert not np.array_equal(layer.lora_A, initial_A) or not np.array_equal(layer.lora_B, initial_B)

@pytest.mark.asyncio
async def test_generate_response_stream():
    query = "What is LoRA and QLoRA?"
    chunks = []
    async for chunk in generate_response_stream(query):
        chunks.append(chunk)

    assert len(chunks) > 0
    full_response = "".join(chunks)
    assert "data: " in full_response
    assert "lora" in full_response.lower() or "qlora" in full_response.lower()

@pytest.mark.asyncio
async def test_train_command_response_stream():
    query = "train: explain coding questions | intro"
    chunks = []
    async for chunk in generate_response_stream(query):
        chunks.append(chunk)

    full_response = "".join(chunks)
    assert "data: " in full_response
    assert "Success" in full_response or "updated" in full_response


@pytest.mark.asyncio
async def test_priya_response_stream():
    from local_ai import generate_priya_response_stream
    query = "Priya mujhe aapse pyaar hai"
    chunks = []
    async for chunk in generate_priya_response_stream(query):
        chunks.append(chunk)

    assert len(chunks) > 0
    full_response = "".join(chunks)
    assert "data: " in full_response
    # Should find references of RAG prediction/mapping or loving sentiment
    assert "priya" in full_response.lower()


@pytest.mark.asyncio
async def test_priya_gussa_and_coding_stream():
    from local_ai import generate_priya_response_stream
    query = "Priya, write a python program or code"
    chunks = []
    async for chunk in generate_priya_response_stream(query):
        chunks.append(chunk)

    full_response = "".join(chunks)
    assert "def calculate_priya_love" in full_response or "python" in full_response.lower()


@pytest.mark.asyncio
async def test_priya_fine_tuning():
    from local_ai import generate_priya_response_stream
    query = "train: print love forever | pyaar"
    chunks = []
    async for chunk in generate_priya_response_stream(query):
        chunks.append(chunk)

    full_response = "".join(chunks)
    assert "Seekh liya" in full_response or "weights" in full_response
