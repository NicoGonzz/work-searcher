# Work Searcher

A general-purpose job-search app built with Streamlit. Search opportunities
across professions and industries with OpenAI web search, or use a local Ollama
model to summarize results without making OpenAI API calls.

> **Work in progress:** Search results are leads, not guaranteed or independently
> verified job listings. Always open the original posting and confirm that it is
> still active before applying.

The prefilled search is currently a software-engineering example focused on
Colombia. Replace it with any role or career, such as nursing, teaching,
accounting, design, sales, or engineering, and include the location and
experience or qualifications you want to target.

## Features

- Search roles across professions, industries, seniority levels, and locations.
- Include relevant experience, education, licenses, certifications, skills,
  salary, work arrangement, and candidate location in the search description.
- OpenAI mode asks for recent postings, original posting dates, direct links,
  location eligibility, role-specific requirements, and source citations.
- Local mode searches the web with DDGS and summarizes results using Ollama.
- Excludes BairesDev and deduplicates results in local search.
- Save and download search reports as Markdown.

## Tech stack

- Python 3.11+
- Streamlit
- OpenAI Responses API with hosted web search
- DDGS web search
- Ollama for local inference

## Search modes

| Mode | What it does | Limitations |
| --- | --- | --- |
| **OpenAI web search** | Uses `gpt-6-luna` and the Responses API to research the requested sources and produce a cited report. | API usage is billed. Each request allows up to 20 tool calls and 12,000 output tokens; these are per-request limits, not a monthly spending cap. |
| **Local search + Ollama** | Runs up to two DDGS searches and summarizes up to 8 deduplicated results with `qwen2.5:3b`. | Does not call OpenAI, but still needs internet for search and Ollama running locally. Search snippets do not verify original posting dates, job status, or country eligibility. |

The OpenAI prompt adapts its role and source queries to the career and industry
in the search description. It requests separate coverage of direct LinkedIn
posts, LinkedIn Jobs, relevant general or specialist job boards and ATS
platforms, and employer career pages. By default, it asks for original postings
from the last 7 days; the search description can specify a different period.
It asks the model to exclude unverified dates from verified counts and not to
invent missing details. Search access and the per-request tool-call limit can
prevent requested source or result counts from being reached.

## Requirements

- Python 3.11 or newer
- Internet access for web search
- An OpenAI API key for OpenAI mode
- Ollama and a downloaded model for local mode

## Setup on Linux or WSL

Create and activate a virtual environment, then install dependencies:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
```

Add your `OPENAI_API_KEY` to `.env` to enable OpenAI mode. The `cp -n` command
does not overwrite an existing `.env`.

For local mode, install [Ollama](https://ollama.com/download/linux) and download
the default model:

```bash
ollama pull qwen2.5:3b
```

Ollama usually starts as a service. If it is not running, start it in another
terminal:

```bash
ollama serve
```

## Run

Activate the virtual environment and start Streamlit:

```bash
source .venv/bin/activate
streamlit run app.py
```

Open the **Local URL** printed by Streamlit, usually
`http://localhost:8501`. Select a search mode, enter a focused job-search
description for any career, and click **Search jobs**. The prefilled example
is for software jobs in Colombia; replace it with your target profession and
location. A search starts only after you submit the form.

## Run tests

```bash
python -m unittest discover -s tests -v
```

## API costs and budget

OpenAI API billing is separate from ChatGPT plans. OpenAI mode can incur charges
for model input/output tokens, web search actions, and search-result content.
The 20-tool-call and 12,000-output-token limits apply to one request only; they
do not limit the number of requests or monthly spending. See the current
[API pricing](https://developers.openai.com/api/docs/pricing) and
[web search pricing](https://developers.openai.com/api/docs/guides/tools-web-search)
before using the OpenAI mode.

If you have a strict monthly budget, set a project-level monthly spend limit in
the OpenAI API platform and enable **Enforce a hard limit**. Enforcement may
not be instantaneous, so leave a buffer below your maximum budget. See OpenAI's
guide to [project spend limits](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform).
For low-cost testing, use local mode; it does not use OpenAI, but it does not
provide the same source and date verification.

## Privacy and limitations

- Never commit `.env` or paste an API key into an issue, pull request, or chat.
  `.env` is ignored by Git; `.env.example` is a safe template.
- Search results can be incomplete, stale, closed, or inaccurate. Confirm every
  opportunity on its original page.
- Remote does not necessarily mean open to candidates in Colombia.
- LinkedIn may restrict automated access. This app does not bypass login pages,
  CAPTCHAs, or other access controls.
- The app does not apply for jobs, message recruiters, or submit personal data.
- The Streamlit app has no user authentication. Do not expose it publicly with
  an active API key unless you add appropriate access controls.
- Generated reports are stored locally under `data/searches/`, which is ignored
  by Git.

## Project layout

```text
app.py              Streamlit UI, search flows, prompts, and report handling
tests/test_app.py   Unit tests
requirements.txt    Python dependencies
.env.example        Environment variable template
```
