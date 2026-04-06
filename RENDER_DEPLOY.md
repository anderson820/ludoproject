**Render Deploy**

Push this project to a GitHub repo, then create a new Render Web Service from that repo.

Render will read `render.yaml` automatically if the repo root contains it.

CI/CD status:

- GitHub Actions now runs API smoke tests and a Docker build on pushes to `main` and on pull requests.
- Render handles continuous deployment after the repo is connected because `render.yaml` has `autoDeploy: true`.

Required Render settings:

- Runtime: `Docker`
- Health check path: `/health`

Required environment variables:

- `MCP_SERVER_URL`
  Value: your MCP endpoint, for example `https://blueprintmcp.aistechnolabs.pro/mcp`
- `MCP_API_KEY`
  Value: your MCP bearer token
- `ANTHROPIC_BASE_URL`
  Value: your LightLLM endpoint, for example `https://blueprintmcp.aistechnolabs.pro/llm`
- `ANTHROPIC_AUTH_TOKEN`
  Value: your LightLLM virtual key

Optional environment variables:

- `ANTHROPIC_API_KEY`
  Use only if your provider expects API key auth instead of bearer auth
- `ANTHROPIC_MODEL`
  Leave blank to let the app resolve a model from the server automatically
- `ENVIRONMENT`
  Set to `production`

Deploy flow:

1. Push code to GitHub.
2. In Render, click `New +` then `Blueprint`.
3. Connect the repo.
4. Add the env vars above.
5. Deploy.

Post-deploy checks:

- `/health`
- `/health/full`
- `/docs`

If the site loads but AI coach falls back to local coaching, check:

- `MCP_SERVER_URL`
- `MCP_API_KEY`
- `ANTHROPIC_BASE_URL`
- `ANTHROPIC_AUTH_TOKEN`
