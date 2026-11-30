# Work Searcher

A general-purpose job-search app built with Streamlit. Search opportunities
across professions and industries with OpenAI web search, or use a local Ollama
model to summarize results without making OpenAI API calls.

> **Work in progress:** Search results are leads, not guaranteed or independently
> verified job listings. Always open the original posting and confirm that it is
> still active before applying.

The app is not limited to a particular profession. Search for roles such as
nursing, teaching, accounting, design, sales, or engineering by entering the
career and qualifications you want to target.

## Features

- Search roles across professions, industries, seniority levels, and locations.
- Choose a country and city directly in the app; Colombia includes a city list,
  while other countries allow a manually entered city or region.
- Include relevant experience, education, licenses, certifications, skills,
  salary, work arrangement, and candidate location in the search description.
- Upload a PDF, DOCX, or TXT resume for local Ollama analysis and editable
  profession, skills, and role suggestions.
- Keep resume analysis provider-independent behind a small adapter interface;
  Ollama is the currently implemented provider.
- Include related "stretch" roles that ask for more experience or skills, with
  possible gaps called out instead of automatically excluding those jobs.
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
- pypdf and python-docx for local resume text extraction
- Ollama for local inference

Resume analysis is accessed through the `ResumeAnalyzer` interface, with
`OllamaResumeAnalyzer` as its current implementation. This keeps provider
integration separate from resume extraction and profile handling. Other
providers, such as Copilot SDK, can be added as adapters; they are not currently
implemented.

## Search modes

| Mode | What it does | Limitations |
| --- | --- | --- |
| **OpenAI web search** | Uses `gpt-6-luna` and the Responses API to research the requested sources and produce a cited report. | API usage is billed. Each request allows up to 12 tool calls and 6,000 output tokens, with medium search context and low reasoning effort. These are per-request limits, not a monthly spending cap. |
| **Local search + Ollama** | Runs up to two DDGS searches and summarizes up to 8 deduplicated results with `qwen2.5:3b`. | Does not call OpenAI, but still needs internet for search and Ollama running locally. Search snippets do not verify original posting dates, job status, or country eligibility. |

The OpenAI prompt adapts its role and source queries to the career and industry
in the search description. It requests separate coverage of direct LinkedIn
posts, LinkedIn Jobs, relevant general or specialist job boards and ATS
platforms, and employer career pages. By default, it asks for original postings
from the last 7 days; the search description can specify a different period.
It asks the model to exclude unverified dates from verified counts and not to
invent missing details. The requested source counts are goals, not guarantees;
the hard limit of 12 web-tool calls may prevent every category or count from
being completed. The model is instructed to return a partial report rather than
continue searching without producing a final answer.

## Requirements

- Python 3.11 or newer
- Internet access for web search
- An OpenAI API key for OpenAI mode
- Ollama and a downloaded model for local mode and resume analysis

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

`RESUME_ANALYSIS_PROVIDER=ollama` selects the currently supported resume
analyzer. The provider name is configurable so another adapter can be selected
when one is implemented.

Install [Ollama](https://ollama.com/download/linux) and download the default
model for local search and resume analysis:

```bash
ollama pull qwen2.5:3b
```

Ollama usually starts as a service. If it is not running, start it in another
terminal:

```bash
ollama serve
```

If the app reports that `qwen2.5:3b` is not installed, download it and retry:

```bash
ollama pull qwen2.5:3b
ollama list
```

### Troubleshooting Ollama downloads on WSL2

If `ollama pull qwen2.5:3b` fails with a DNS error such as `server
misbehaving`, first check whether WSL2 can resolve and reach the Ollama
registry. This can be an intermittent WSL or network issue; it does not
necessarily mean Ollama or the model installation is broken.

1. In Windows PowerShell, restart WSL. This shuts down all running WSL
   distributions:

   ```powershell
   wsl --shutdown
   ```

2. Reopen Ubuntu and check DNS and HTTPS connectivity:

   ```bash
   getent hosts registry.ollama.ai
   curl -4 -Iv --connect-timeout 10 https://registry.ollama.ai/v2/
   ```

   `getent` should return an address. An HTTP response from `curl` (including
   an authorization response such as 401) confirms that the registry is
   reachable; it does not indicate whether a particular model is installed.

3. If WSL still cannot connect, check port 443 from Windows PowerShell:

   ```powershell
   Test-NetConnection registry.ollama.ai -Port 443
   ```

   If Windows can connect but WSL cannot, troubleshoot WSL/network connectivity
   before changing configuration. Do not edit `/etc/resolv.conf`, `/etc/wsl.conf`,
   DNS, or firewall settings as a first step.

4. Once DNS and HTTPS work in WSL, download and confirm the model:

   ```bash
   ollama pull qwen2.5:3b
   ollama list
   ```

Other useful Ollama commands:

```bash
ollama run qwen2.5:3b
ollama rm qwen2.5:3b  # Removes the local model; not required for troubleshooting.
```

## Run

Activate the virtual environment and start Streamlit:

```bash
source .venv/bin/activate
streamlit run app.py
```

Open the **Local URL** printed by Streamlit, usually
`http://localhost:8501`. Choose a country and city, then enter a profession and
any known experience, education, skills, credentials, or target roles. Colombia
shows a city selector; other locations can be typed manually.

To use a resume, upload a PDF, DOCX, or UTF-8 TXT file and click **Analyze resume
with Ollama**. The app extracts text locally and sends it to the configured
Ollama endpoint for analysis. Review and edit the suggested profile and roles:
the model may miss qualifications or misunderstand the resume. Scanned PDFs
that require OCR are not supported.

The app suggests roles supported by the resume and related stretch roles. It
does not automatically exclude a related job because the resume lists fewer
years or skills; it asks the search report to point out potential gaps. Add
salary, schedule, work arrangement, or other preferences and click **Search
jobs**. A search starts only after submission.

## Run tests

```bash
python -m unittest discover -s tests -v
```

## API costs and budget

OpenAI API billing is separate from ChatGPT plans. OpenAI mode can incur charges
for model input/output tokens, web search actions, and search-result content.
The 12-tool-call and 6,000-output-token limits apply to one request only; they
do not limit the number of requests or monthly spending. At $0.01 per billable
web search action, the search-action portion is at most about $0.12 per request
if all 12 allowed tool calls are billable searches; model and search-content
tokens are additional. See the current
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
- Resume files are not written to disk by the app. Resume extraction happens in
  the Streamlit process and analysis is sent only to the configured Ollama
  endpoint. If OpenAI search is selected, the structured profile/search
  criteria are sent to OpenAI; the uploaded file contents are not.
- Use a local Ollama endpoint if you want resume analysis to remain on your
  computer. A custom remote `OLLAMA_BASE_URL` sends the resume text to that
  server.
- Search results can be incomplete, stale, closed, or inaccurate. Confirm every
  opportunity on its original page.
- Remote does not necessarily mean open to candidates in Colombia.
- LinkedIn may restrict automated access. This app does not bypass login pages,
  CAPTCHAs, or other access controls.
- The app does not apply for jobs, message recruiters, or submit personal data.
- Resume analysis is advisory, may omit details, and does not verify a person's
  qualifications.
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
