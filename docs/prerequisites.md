# DoorKnock System Prerequisites and Supporting Services

Traditional Chinese original: [prerequisites-ZH.md](prerequisites-ZH.md)

This document describes the runtime requirements, core dependencies, and Model Context Protocol (MCP) server configuration for DoorKnock.

---

## 1. Core runtime

For a clean checkout use Python 3.11+ with uv, Git and npm. Use Node 22.22.2 to reproduce the Windows test environment. Vite accepts Node 20.19+ on the 20.x line or 22.12+, but the frontend tests also run TypeScript directly in Node. Python 3.12.13, uv 0.12.13 and npm 10.9.7 were installed at handoff. The Python lockfile supplies Typst.

**Optional services.** Choose the in-app provider only for AI operations that require it. Gemini uses a local key and Codex uses an authenticated CLI. GitHub MCP, LinkedIn MCP, Sepia and Go tooling are optional. The integration notes below describe previous configurations. Check available tools in the new client before using them. Review any editor configuration before enabling it.

## 2. Optional Sepia agent skill

DoorKnock does not bundle or copy the third-party Sepia skills. If you want Sepia-assisted writing workflows, install the complete package from the [upstream Sepia repository](https://github.com/Nanako0129/sepia) and follow its current installation and license instructions. The upstream project is MIT licensed ([license](https://github.com/Nanako0129/sepia/blob/main/LICENSE)).

For Codex CLI, the upstream currently documents:

~~~sh
codex plugin marketplace add Nanako0129/sepia
codex plugin add sepia@sepia
~~~

For agents supported by the Skills CLI, the upstream also documents:

~~~sh
npx skills add Nanako0129/sepia -g
~~~

Install the complete package rather than an individual wrapper; the operation-specific entries depend on the canonical Sepia skill. Check the upstream README for updates and instructions for other agents.

---

## 3. LinkedIn MCP server (`linkedin-mcp-server`)

> **Repository:** [stickerdaniel/linkedin-mcp-server](https://github.com/stickerdaniel/linkedin-mcp-server)
>
> **Configuration path:** `~/.gemini/config/mcp_config.json` (also supports `.vscode/mcp.json`)

### 3.1 Server configuration (recommended native `uvx` mode)

~~~json
"linkedin-mcp-server": {
  "command": "uvx",
  "args": [
    "mcp-server-linkedin@latest"
  ],
  "env": {
    "UV_HTTP_TIMEOUT": "300",
    "PYTHONIOENCODING": "utf-8"
  }
}
~~~

### 3.2 Roles and capabilities

- **People and decision-maker research:** 19 dedicated tools, including `search_people`, `get_person_profile`, `get_company_profile`, `get_company_employees`, and `get_company_posts`.
- **Finding authentic conversation hooks:** Extract current technical challenges from recent posts by managers or peers to inform a relevant cold outreach opening.

### 3.3 Runtime requirements and precautions

1. **Benefits of native `uvx` execution:**
   - Compared with Docker, native `uvx` shares the host user's persistent profile at `~/.linkedin-mcp/profile`. This reduces container startup overhead and the risk of Docker stalls on Windows.
   - On first use, it downloads Patchright Chromium in the background to `~/.linkedin-mcp/patchright-browsers`.
2. **Check authentication and sign in:**
   - Check the sign-in status:

     ~~~powershell
     $env:PYTHONIOENCODING="utf-8"; uvx mcp-server-linkedin@latest --status
     ~~~

   - If you are not signed in or your cookies have expired, start an interactive browser sign-in:

     ~~~powershell
     uvx mcp-server-linkedin@latest --login
     ~~~

   - You can also import an existing session from your everyday browser:

     ~~~powershell
     uvx mcp-server-linkedin@latest --import-from-browser auto
     ~~~
3. **Fail-closed safety rule:**
   - Never send a message or connection request without confirmation. Generate a draft first and require the user to approve it.

---

## 4. Optional GitHub MCP server

Start with ordinary Git for checkout and history review. If the chosen client needs a GitHub integration, review the [upstream project](https://github.com/github/github-mcp-server) and the existing [editor configuration](../.vscode/mcp.json) before enabling it. Check the client’s actual tools and authorization. Do not assume it reads the VS Code configuration.

For a handoff, use read access to the selected repository. Keep credentials in a trusted credential store. Never print tokens into the terminal transcript, paste them into a prompt, or store them in tracked configuration. Publication requires separate authorization.

## 5. Candidate single source of truth

DoorKnock follows a strict anti-hallucination rule: generated documents must be grounded entirely in local evidence.

1. **`workspace/master_evidence/master_evidence.yaml`:**
   - The candidate's evidence record, including verified experience, projects, education, skills, and supporting claims.
2. **`workspace/profile.yaml`:**
   - Candidate-specific identity, contact, and other profile fields supplied by the user.

---

## 6. Prerequisites checklist

Run from the root of a clean checkout. Install Chrome for browser checks. Build once before testing and keep the build unchanged until the suite finishes.

```powershell
uv sync --locked --extra dev
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend test
uv run pytest tests
```

For Windows cache errors see the [frontend guide](../frontend/README.md). The privacy comparison may skip without local comparison inputs. Record skips separately. For startup and optional AI configuration see [Run it locally](../README.md#run-it-locally).
