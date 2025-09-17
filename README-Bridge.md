# MCP to HTTP Bridge Setup

This HTTP bridge allows Azure AI Foundry (or any HTTP client) to access your MCP GitHub context server.

## Installation

1. **Install additional dependencies:**
```bash
pip install fastapi uvicorn pydantic
```

2. **Make sure your MCP server is working:**
```bash
# Test that mcp_server.py works
python mcp_server.py
# Ctrl+C to exit
```

3. **Set your GitHub token:**
```bash
export GITHUB_TOKEN="your_github_token_here"
```

## Running the Bridge

```bash
python mcp_http_bridge.py
```

Or with uvicorn for production:
```bash
uvicorn mcp_http_bridge:app --host 0.0.0.0 --port 8000
```

The server will start on `http://localhost:8000`

## API Endpoints

### Health Check
```bash
curl http://localhost:8000/health
```

### Set Repository
```bash
curl -X POST "http://localhost:8000/repository/set" \
  -H "Content-Type: application/json" \
  -d '{"repo_url": "https://github.com/octocat/Hello-World", "branch": "master"}'
```

### Get File Content
```bash
curl -X POST "http://localhost:8000/file/get" \
  -H "Content-Type: application/json" \
  -d '{"file_path": "README"}'
```

### List Files
```bash
curl -X POST "http://localhost:8000/files/list" \
  -H "Content-Type: application/json" \
  -d '{"directory_path": ""}'
```

### Search Code
```bash
curl -X POST "http://localhost:8000/code/search" \
  -H "Content-Type: application/json" \
  -d '{"query": "hello"}'
```

### Get Error Context (Main RCA Endpoint)
```bash
curl -X POST "http://localhost:8000/error/context" \
  -H "Content-Type: application/json" \
  -d '{"error_message": "NameError: undefined_function", "file_path": "README"}'
```

### One-Shot RCA Analysis
```bash
curl -X POST "http://localhost:8000/rca/analyze?repo_url=https://github.com/octocat/Hello-World&error_message=NameError:%20test&branch=master"
```

## Integration with Azure AI Foundry

In your Azure AI Foundry setup, you can now call these HTTP endpoints:

### Python Example:
```python
import requests

# Your RCA SDK can make HTTP calls like this:
response = requests.post('http://localhost:8000/rca/analyze', params={
    'repo_url': 'https://github.com/your-org/your-repo',
    'error_message': 'AttributeError: NoneType object has no attribute process',
    'file_path': 'src/main.py'
})

context = response.json()
# Pass this context to Azure AI Foundry for analysis
```

### Azure AI Foundry Function Calling:
```json
{
  "name": "get_error_context",
  "description": "Get code context for error analysis",
  "parameters": {
    "type": "object",
    "properties": {
      "repo_url": {"type": "string"},
      "error_message": {"type": "string"},
      "file_path": {"type": "string"}
    }
  },
  "url": "http://your-bridge-server:8000/rca/analyze"
}
```

## API Documentation

Once running, visit:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Deployment Options

### Local Development:
```bash
python mcp_http_bridge.py
```

### Production (with Gunicorn):
```bash
pip install gunicorn
gunicorn mcp_http_bridge:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

### Docker:
```dockerfile
FROM python:3.9-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "mcp_http_bridge:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Cloud Deployment:
- Deploy to Azure Container Instances
- Use Azure App Service
- Deploy to any cloud provider with Docker support

## Architecture Flow

```
Azure AI Foundry → HTTP Request → Bridge Server → MCP Server → GitHub API → Response
```

## Error Handling

The bridge includes:
- Automatic MCP server restart if it crashes
- Proper error propagation to HTTP responses
- Request/response logging
- Health check endpoints

## Security Notes

- **GitHub Token**: Keep your token secure
- **Network**: Consider using HTTPS in production
- **Authentication**: Add auth to the bridge if needed for production use

Your RCA SDK can now make simple HTTP calls to get GitHub context for error analysis!