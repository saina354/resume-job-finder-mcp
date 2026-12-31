# Resume Job Finder MCP

A personal MCP server for Claude Desktop. It reads your PDF/DOCX resume, searches job platforms,
scores each job with a transparent method and checks links.

## Platform status
| Platform | How it works | What you need |
|---|---|---|
| Remotive, Remote OK | Public API, remote jobs only | Nothing |
| Arbeitnow | Public API, mainly Europe | Nothing |
| Adzuna | Official API | Free App ID and key |
| Jooble | Official API (one key per country site) | API key |
| Company careers | Greenhouse, Lever, Ashby public boards | Company tokens in `.env` |
| Google for Jobs (JSearch) | Third-party API | API key |
| LinkedIn, Indeed, Naukri, Foundit | **No direct integration** | Appear only if JSearch returns them |

For India, set up **JSearch, Adzuna and Jooble** first. The keyless boards have limited India coverage.
The connectors were tested against mocked responses, not live platforms. Run one search after setup
and read the `platforms` section of the result.

## Features
10 MCP tools, resume parsing and analysis, preferences, combined filters, 0-100% match score with
breakdown, duplicate removal, removal of listings detected as expired, three verification states, local storage.

## Setup (Windows PowerShell)
Install Python 3.11 or newer, then **open a new PowerShell window**:

```powershell
winget install -e --id Python.Python.3.12
```

Unzip the project (change the zip path if needed):

```powershell
Expand-Archive "$HOME\Downloads\resume-job-finder-mcp.zip" -DestinationPath "C:\mcp"
cd C:\mcp\resume-job-finder-mcp
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

If you already have Python 3.11 or 3.13, use that number after `py -`.

### API keys
- Adzuna: https://developer.adzuna.com
- Jooble (India): https://in.jooble.org/api/about
- JSearch: https://www.openwebninja.com

Check each provider's current limits and terms.

### Shortcut
After installing Python and unzipping, this does the venv, install, `.env` and tests, then prints
your Claude Desktop config:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

## Test and start
```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe main.py
```
The second command waits silently for an MCP client. That is normal; press Ctrl+C to stop.
Claude Desktop starts the server itself.

## Connect to Claude Desktop
1. Open **Settings > Desktop app**, choose **Manage** next to Extensions, scroll to **Local MCP servers**.
2. Click **Edit config** and open `claude_desktop_config.json`.
3. Add the `mcpServers` entry inside the existing outer braces (keep other settings; merge if it exists):

```json
{
  "mcpServers": {
    "resume-job-finder": {
      "command": "C:\\mcp\\resume-job-finder-mcp\\.venv\\Scripts\\python.exe",
      "args": ["C:\\mcp\\resume-job-finder-mcp\\main.py"]
    }
  }
}
```

4. Quit Claude completely (also from the system tray) and reopen it.
5. The server should show as running under Local MCP servers, and be switched on in the chat's **+** menu.

Menu names can change: https://support.claude.com/en/articles/10949351

## Use
Copy your resume into the inbox. A file attached to a Claude chat is **not** passed to this server.

```powershell
Copy-Item "$HOME\Documents\MyResume.pdf" C:\mcp\resume-job-finder-mcp\data\inbox\
```

Then ask Claude:
- "Upload my resume MyResume.pdf and analyse it."
- "Find frontend developer jobs in Kolkata."
- "Find remote React developer jobs worldwide and match them with my resume."
- "Verify the link of the second job."

## Verification meaning
- **verified**: listed now on the employer's own board API, or the page has matching JobPosting data with a
  future closing date. It is strong evidence, not a guarantee.
- **unverified**: not enough evidence (most aggregator links, blocked pages).
- **expired**: 404/410, closed wording, past closing date, or removed from the employer board.

## Troubleshooting
| Problem | Fix |
|---|---|
| Server shows failed | View logs; check both paths and double backslashes |
| No tools or all servers missing | Check for a JSON mistake, then fully restart Claude |
| `No module named fastmcp` | `command` must point to the `.venv` python.exe |
| `needs_credentials` | Fill `.env`, restart Claude |
| Few India results | Add JSearch, Adzuna and Jooble keys; use a broader title |
| Resume refused | Put it in `data\inbox`; scanned PDFs have no text |

## Limitations
- Resume analysis is keyword and rule based; skills outside `app/resume/profile.py` are missed (add them there).
- Aggregators often return short snippets, which lowers skill-match confidence.
- Salary filters do not convert currencies. Jobs with unknown values are kept, not guessed.
- Each search reads only the first page or two from each platform.

## Privacy
The resume stays in `data/`. Tool results (profile, and redacted text if requested) are sent to Claude.
Search queries go to the job platforms; the resume file does not. Never commit `.env`.
