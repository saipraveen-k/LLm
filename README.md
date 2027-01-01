# LLM-Based Intelligent Document Understanding System

Ask questions in plain language about your own documents. The program finds the passages that matter, lets an OpenAI model decide from those passages only, and returns the answer with the clauses it is based on.

It reads **PDF, DOCX, email (EML) and text files**.

## Run it

Needs Python 3.10 or newer and an [OpenAI API key](https://platform.openai.com/api-keys). OpenAI charges for each question.

```bash
git clone https://github.com/saipraveen-k/LLm.git
cd LLm
pip install -r requirements.txt
```

Set the key, then start the server:

```bash
export OPENAI_API_KEY=your-key          # Windows PowerShell: $env:OPENAI_API_KEY = "your-key"
uvicorn app:app
```

Open http://127.0.0.1:8000/docs to try it in the browser, or send a question yourself:

```bash
curl -X POST http://127.0.0.1:8000/evaluate_query \
  -H "Content-Type: application/json" \
  -d '{"query": "46-year-old male, knee surgery in Pune, 3-month-old insurance policy"}'
```

The answer has this form (the wording differs each time):

```json
{
  "query_details": {
    "age": 46,
    "procedure": "knee surgery",
    "location": "Pune",
    "policy_duration": "3 months"
  },
  "decision": {
    "decision": "no",
    "answer": "Planned knee surgery is only covered after 24 months.",
    "justification": [
      {
        "source": "sample_policy.txt",
        "clause": "Planned joint surgery, such as knee or hip surgery, is covered after the policy has been active for 24 months."
      }
    ]
  }
}
```

## Use your own documents

Put them in `documents/` and restart the server. The folder comes with a made-up sample policy. Your documents' text is sent to OpenAI. Scanned PDFs without a text layer can't be read.

The server has no login, so don't put it on the internet as it is.

## How it works

| File | What it does |
|---|---|
| `docs_parser.py` | Reads the text out of each file |
| `vector_store.py` | Splits the text into passages and finds the closest ones to a question |
| `rag_engine.py` | Asks the model to answer from those passages and name the clauses |
| `query_parser.py` | Picks age, procedure, place and policy duration out of the question |
| `app.py` | The web API |

`sample_program.py` is a separate small calculator and is not part of the system.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

They use a pretend OpenAI server, so they need no key.

## License

This project is licensed under the MIT License.
