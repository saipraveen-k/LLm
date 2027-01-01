"""The real OpenAI library runs against a pretend server, so the tests need no key and no internet."""
import json
import re
from email.message import EmailMessage

import httpx
import pytest
from docx import Document
from fastapi.testclient import TestClient
from openai import OpenAI

import app as application
from docs_parser import load_documents
from query_parser import extract_info
from vector_store import split_text

WORDS = ["surgery", "knee", "claim", "rent", "accident", "email"]


def pretend_openai(request):
    body = json.loads(request.content)
    if request.url.path.endswith("/embeddings"):
        data = [{"object": "embedding", "index": i, "embedding": [text.lower().count(w) for w in WORDS]} for i, text in enumerate(body["input"])]
        return httpx.Response(200, json={"object": "list", "model": "m", "data": data, "usage": {"prompt_tokens": 1, "total_tokens": 1}})
    prompt = body["messages"][1]["content"]
    first = re.search(r"File: (.+)\n(.+)", prompt)
    answer = {"decision": "yes", "answer": "Covered.", "justification": [{"source": first[1], "clause": first[2]}]}
    message = {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": json.dumps(answer)}}
    return httpx.Response(200, json={"id": "1", "object": "chat.completion", "created": 1, "model": "m", "choices": [message]})


@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    monkeypatch.setattr(application, "DOCUMENTS", tmp_path)
    use_server(monkeypatch, pretend_openai)
    application.get_store.cache_clear()
    yield TestClient(application.app)
    application.get_store.cache_clear()


def use_server(monkeypatch, handler):
    client = lambda **options: OpenAI(max_retries=0, http_client=httpx.Client(transport=httpx.MockTransport(handler)), **options)
    monkeypatch.setattr(application, "OpenAI", client)


def write_pdf(path, text):
    stream = f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET".encode()
    objects = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
               b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
               b"<</Length %d>>stream\n%s\nendstream" % (len(stream), stream), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj%s\nendobj\n" % (number, body)
    table = b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    path.write_bytes(out + b"xref\n0 6\n0000000000 65535 f \n" + table + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % len(out))


def write_all_formats(folder):
    write_pdf(folder / "policy.pdf", "Knee surgery is covered after 24 months")
    document = Document()
    document.add_paragraph("Claims are paid in ten days")
    document.add_table(1, 2).rows[0].cells[0].text = "Room rent"
    document.save(str(folder / "claims.docx"))
    message = EmailMessage()
    message["Subject"] = "Your question"
    message.set_content("<style>p{}</style><p>Accident &amp; emergency is covered</p>", subtype="html")
    (folder / "mail.eml").write_bytes(message.as_bytes())
    (folder / "notes.txt").write_text("plain notes", encoding="utf-8")
    (folder / "photo.png").write_bytes(b"not a document")
    (folder / "empty.txt").write_text(" ", encoding="utf-8")


def test_reads_every_format(tmp_path):
    write_all_formats(tmp_path)
    texts = load_documents(tmp_path)
    assert sorted(texts) == ["claims.docx", "mail.eml", "notes.txt", "policy.pdf"]
    assert "covered after 24 months" in texts["policy.pdf"]
    assert "ten days" in texts["claims.docx"] and "Room rent" in texts["claims.docx"]
    assert "Your question" in texts["mail.eml"] and "Accident & emergency" in texts["mail.eml"] and "<p>" not in texts["mail.eml"]


def test_splitting_keeps_all_text():
    text = "".join(chr(97 + i % 26) for i in range(2500))
    parts = split_text(text)
    assert parts[0] + "".join(part[200:] for part in parts[1:]) == text
    assert split_text("short") == ["short"]


def test_answers_from_the_best_document(api, tmp_path):
    write_all_formats(tmp_path)
    reply = api.post("/evaluate_query", json={"query": "46-year-old male, knee surgery in Pune, 3-month-old insurance policy"})
    assert reply.status_code == 200
    assert reply.json()["query_details"] == {"age": 46, "procedure": "knee surgery", "location": "Pune", "policy_duration": "3 months"}
    assert reply.json()["decision"]["justification"][0]["source"] == "policy.pdf"


def test_explains_what_is_missing(api, monkeypatch):
    assert "documents folder" in api.post("/evaluate_query", json={"query": "Is it covered?"}).json()["detail"]
    monkeypatch.delenv("OPENAI_API_KEY")
    reply = api.post("/evaluate_query", json={"query": "Is it covered?"})
    assert reply.status_code == 503 and "OPENAI_API_KEY" in reply.json()["detail"]
    assert api.post("/evaluate_query", json={"query": ""}).status_code == 422


def test_openai_failure_is_reported(api, monkeypatch, tmp_path):
    write_all_formats(tmp_path)
    use_server(monkeypatch, lambda request: httpx.Response(401, json={"error": {"message": "secret detail"}}))
    reply = api.post("/evaluate_query", json={"query": "Is it covered?"})
    assert reply.status_code == 502 and "secret detail" not in reply.text


@pytest.mark.parametrize("query, expected", [
    ("Is surgery covered under my 2 year policy?", (None, "surgery", None, "2 years")),
    ("What is covered in my policy?", (None, None, None, None)),
    ("1-month-old policy, heart surgery, 60 yrs old, in Delhi", (60, "heart surgery", "Delhi", "1 month")),
])
def test_reads_details_from_the_question(query, expected):
    assert tuple(extract_info(query).values()) == expected
