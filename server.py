#!/usr/bin/env python3
"""
Simple MCP Server for GitHub Codebase Context
A basic POC that provides codebase context from GitHub repositories
"""

import json
import sys
import asyncio
import aiohttp
import base64
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
import os
from urllib.parse import urlparse

@dataclass
class GitHubFile:
    path: str
    content: str
    size: int
    type: str

class GitHubClient:
    def __init__(self, token: Optional[str] = None):
        self.token = token
        self.base_url = "https://api.github.com"
        
    async def get_file_content(self, owner: str, repo: str, path: str, branch: str = "main") -> Optional[str]:
        """Get content of a specific file from GitHub"""
        url = f"{self.base_url}/repos/{owner}/{repo}/contents/{path}"
        params = {"ref": branch}
        
        headers = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
            
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(url, headers=headers, params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data.get("encoding") == "base64":
                            content = base64.b64decode(data["content"]).decode('utf-8')
                            return content
                    return None
            except Exception as e:
                print(f"Error fetching file {path}: {e}", file=sys.stderr)
                return None
    
    async def list_files(self, owner: str, repo: str, path: str = "", branch: str = "main") -> List[Dict]:
        """List files in a directory"""
        url = f"{self.base_url}/repos/{owner}/{repo}/contents/{path}"
        params = {"ref": branch}
        
        headers = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
            
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(url, headers=headers, params=params) as response:
                    if response.status == 200:
                        return await response.json()
                    return []
            except Exception as e:
                print(f"Error listing files in {path}: {e}", file=sys.stderr)
                return []
    
    async def search_code(self, owner: str, repo: str, query: str) -> List[Dict]:
        """Search for code in the repository"""
        url = f"{self.base_url}/search/code"
        params = {
            "q": f"{query} repo:{owner}/{repo}",
            "per_page": 10
        }
        
        headers = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
            
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(url, headers=headers, params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        return data.get("items", [])
                    return []
            except Exception as e:
                print(f"Error searching code: {e}", file=sys.stderr)
                return []

class MCPServer:
    def __init__(self):
        self.github_client = GitHubClient(token="ghp_ZvjzqEklNGq5qvrc4P4BD3BU70RtDI1dREMOVED")
        self.current_repo = None
        
    async def handle_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Handle incoming MCP requests"""
        method = request.get("method")
        params = request.get("params", {})
        request_id = request.get("id")
        
        try:
            if method == "initialize":
                return self._create_response(request_id, {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {}
                    },
                    "serverInfo": {
                        "name": "github-context-server",
                        "version": "0.1.0"
                    }
                })
            
            elif method == "tools/list":
                return self._create_response(request_id, {
                    "tools": [
                        {
                            "name": "set_repository",
                            "description": "Set the GitHub repository to work with",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "repo_url": {
                                        "type": "string",
                                        "description": "GitHub repository URL (e.g., https://github.com/owner/repo)"
                                    },
                                    "branch": {
                                        "type": "string",
                                        "description": "Branch name (default: main)",
                                        "default": "main"
                                    }
                                },
                                "required": ["repo_url"]
                            }
                        },
                        {
                            "name": "get_file",
                            "description": "Get content of a specific file from the repository",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "file_path": {
                                        "type": "string",
                                        "description": "Path to the file in the repository"
                                    }
                                },
                                "required": ["file_path"]
                            }
                        },
                        {
                            "name": "list_files",
                            "description": "List files in a directory",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "directory_path": {
                                        "type": "string",
                                        "description": "Directory path (empty for root)",
                                        "default": ""
                                    }
                                }
                            }
                        },
                        {
                            "name": "search_code",
                            "description": "Search for code patterns in the repository",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "query": {
                                        "type": "string",
                                        "description": "Search query (function names, error messages, etc.)"
                                    }
                                },
                                "required": ["query"]
                            }
                        },
                        {
                            "name": "get_error_context",
                            "description": "Get relevant code context for an error",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "error_message": {
                                        "type": "string",
                                        "description": "The error message or stack trace"
                                    },
                                    "file_path": {
                                        "type": "string",
                                        "description": "File path from error (if available)"
                                    }
                                },
                                "required": ["error_message"]
                            }
                        }
                    ]
                })
            
            elif method == "tools/call":
                tool_name = params.get("name")
                arguments = params.get("arguments", {})
                
                if tool_name == "set_repository":
                    return await self._set_repository(request_id, arguments)
                elif tool_name == "get_file":
                    return await self._get_file(request_id, arguments)
                elif tool_name == "list_files":
                    return await self._list_files(request_id, arguments)
                elif tool_name == "search_code":
                    return await self._search_code(request_id, arguments)
                elif tool_name == "get_error_context":
                    return await self._get_error_context(request_id, arguments)
                else:
                    return self._create_error_response(request_id, f"Unknown tool: {tool_name}")
            
            else:
                return self._create_error_response(request_id, f"Unknown method: {method}")
                
        except Exception as e:
            return self._create_error_response(request_id, str(e))
    
    def _parse_repo_url(self, repo_url: str) -> tuple:
        """Parse GitHub repository URL to extract owner and repo name"""
        try:
            parsed = urlparse(repo_url)
            path_parts = parsed.path.strip('/').split('/')
            if len(path_parts) >= 2:
                return path_parts[0], path_parts[1]
            raise ValueError("Invalid repository URL format")
        except Exception:
            raise ValueError("Could not parse repository URL. Use format: https://github.com/owner/repo")
    
    async def _set_repository(self, request_id: str, arguments: Dict) -> Dict:
        """Set the current repository"""
        repo_url = arguments.get("repo_url")
        branch = arguments.get("branch", "main")
        
        owner, repo = self._parse_repo_url(repo_url)
        self.current_repo = {
            "owner": owner,
            "repo": repo,
            "branch": branch
        }
        
        return self._create_response(request_id, {
            "content": [
                {
                    "type": "text",
                    "text": f"Repository set to {owner}/{repo} (branch: {branch})"
                }
            ]
        })
    
    async def _get_file(self, request_id: str, arguments: Dict) -> Dict:
        """Get file content"""
        if not self.current_repo:
            return self._create_error_response(request_id, "No repository set. Use set_repository first.")
        
        file_path = arguments.get("file_path")
        content = await self.github_client.get_file_content(
            self.current_repo["owner"],
            self.current_repo["repo"],
            file_path,
            self.current_repo["branch"]
        )
        
        if content is None:
            return self._create_response(request_id, {
                "content": [
                    {
                        "type": "text",
                        "text": f"Could not fetch file: {file_path}"
                    }
                ]
            })
        
        return self._create_response(request_id, {
            "content": [
                {
                    "type": "text",
                    "text": f"File: {file_path}\n\n```\n{content}\n```"
                }
            ]
        })
    
    async def _list_files(self, request_id: str, arguments: Dict) -> Dict:
        """List files in directory"""
        if not self.current_repo:
            return self._create_error_response(request_id, "No repository set. Use set_repository first.")
        
        directory_path = arguments.get("directory_path", "")
        files = await self.github_client.list_files(
            self.current_repo["owner"],
            self.current_repo["repo"],
            directory_path,
            self.current_repo["branch"]
        )
        
        file_list = []
        for file in files:
            file_list.append(f"- {file['name']} ({file['type']})")
        
        return self._create_response(request_id, {
            "content": [
                {
                    "type": "text",
                    "text": f"Files in {directory_path or 'root'}:\n\n" + "\n".join(file_list)
                }
            ]
        })
    
    async def _search_code(self, request_id: str, arguments: Dict) -> Dict:
        """Search for code"""
        if not self.current_repo:
            return self._create_error_response(request_id, "No repository set. Use set_repository first.")
        
        query = arguments.get("query")
        results = await self.github_client.search_code(
            self.current_repo["owner"],
            self.current_repo["repo"],
            query
        )
        
        if not results:
            return self._create_response(request_id, {
                "content": [
                    {
                        "type": "text",
                        "text": f"No results found for: {query}"
                    }
                ]
            })
        
        search_results = []
        for result in results[:5]:  # Limit to top 5 results
            search_results.append(f"- {result['path']} (Line {result.get('score', 'N/A')})")
        
        return self._create_response(request_id, {
            "content": [
                {
                    "type": "text",
                    "text": f"Search results for '{query}':\n\n" + "\n".join(search_results)
                }
            ]
        })
    
    async def _get_error_context(self, request_id: str, arguments: Dict) -> Dict:
        """Get context for an error - simplified version"""
        if not self.current_repo:
            return self._create_error_response(request_id, "No repository set. Use set_repository first.")
        
        error_message = arguments.get("error_message")
        file_path = arguments.get("file_path")
        
        context_parts = []
        
        # If file path is provided, get the file content
        if file_path:
            content = await self.github_client.get_file_content(
                self.current_repo["owner"],
                self.current_repo["repo"],
                file_path,
                self.current_repo["branch"]
            )
            if content:
                context_parts.append(f"File content for {file_path}:\n```\n{content}\n```\n")
        
        # Try to extract function/class names from error message and search
        words = error_message.split()
        for word in words:
            if word.isidentifier() and len(word) > 3:  # Simple heuristic
                search_results = await self.github_client.search_code(
                    self.current_repo["owner"],
                    self.current_repo["repo"],
                    word
                )
                if search_results:
                    context_parts.append(f"Found '{word}' in: {search_results[0]['path']}")
                    break
        
        if not context_parts:
            context_parts.append("No specific context found. Try providing a file path or searching for specific terms.")
        
        return self._create_response(request_id, {
            "content": [
                {
                    "type": "text",
                    "text": f"Error Context Analysis:\n\nError: {error_message}\n\n" + "\n\n".join(context_parts)
                }
            ]
        })
    
    def _create_response(self, request_id: str, result: Dict) -> Dict:
        """Create a successful response"""
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": result
        }
    
    def _create_error_response(self, request_id: str, message: str) -> Dict:
        """Create an error response"""
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {
                "code": -1,
                "message": message
            }
        }

async def main():
    """Main server loop"""
    server = MCPServer()
    
    while True:
        try:
            # Read request from stdin
            line = await asyncio.get_event_loop().run_in_executor(None, sys.stdin.readline)
            if not line:
                break
            
            request = json.loads(line.strip())
            response = await server.handle_request(request)
            
            # Write response to stdout
            print(json.dumps(response), flush=True)
            
        except json.JSONDecodeError:
            print(json.dumps({
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"}
            }), flush=True)
        except Exception as e:
            print(json.dumps({
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32603, "message": f"Internal error: {str(e)}"}
            }), flush=True)

if __name__ == "__main__":
    asyncio.run(main())