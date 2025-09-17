# Simple MCP GitHub Context Server

A basic Model Context Protocol (MCP) server that provides GitHub repository context for AI-powered Root Cause Analysis.

## Installation

1. **Install dependencies:**
```bash
pip install aiohttp
```

2. **Set up GitHub token (optional but recommended):**
```bash
export GITHUB_TOKEN="your_github_token_here"
```
Without a token, you'll be limited to public repos and lower rate limits.

## Usage

### Running the Server
```bash
python mcp_server.py
```

### Available Tools

1. **set_repository** - Set the GitHub repository to work with
   ```json
   {
     "repo_url": "https://github.com/owner/repo",
     "branch": "main"
   }
   ```

2. **get_file** - Get content of a specific file
   ```json
   {
     "file_path": "src/main.py"
   }
   ```

3. **list_files** - List files in a directory
   ```json
   {
     "directory_path": "src"
   }
   ```

4. **search_code** - Search for code patterns
   ```json
   {
     "query": "function_name"
   }
   ```

5. **get_error_context** - Get relevant context for an error
   ```json
   {
     "error_message": "NameError: name 'undefined_function' is not defined",
     "file_path": "src/main.py"
   }
   ```

## Example Workflow for RCA

1. **Set your repository:**
   ```
   set_repository(repo_url="https://github.com/your-org/your-project")
   ```

2. **When you get an error, extract context:**
   ```
   get_error_context(
     error_message="AttributeError: 'NoneType' object has no attribute 'process'",
     file_path="src/handlers/request_handler.py"
   )
   ```

3. **Search for related code:**
   ```
   search_code(query="process")
   ```

4. **Get specific files for more context:**
   ```
   get_file(file_path="src/handlers/request_handler.py")
   ```

## Integration with Your RCA SDK

This MCP server can be integrated with your RCA SDK to automatically:
- Set the repository based on your project configuration
- Extract file paths from error stack traces
- Provide relevant code context to your LLM for analysis
- Search for related patterns when analyzing errors

## Limitations (POC Version)

- Basic error context extraction (looks for identifiers in error messages)
- No local caching (fetches from GitHub every time)
- Simple file type support
- No advanced code analysis
- Rate limited by GitHub API

## Next Steps for Production

- Add local git repository support
- Implement intelligent code parsing
- Add caching layer
- Support for multiple programming languages
- Better error pattern matching
- Integration with popular logging frameworks