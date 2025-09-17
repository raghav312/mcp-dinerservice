#!/usr/bin/env python3
"""
MCP to HTTP Bridge Server
Wraps the MCP server with HTTP endpoints for Azure AI Foundry integration
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import subprocess
import json
import asyncio
import os
import logging
from typing import Optional, Dict, Any
import threading
import queue

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="MCP GitHub Context Bridge",
    description="HTTP bridge for MCP GitHub context server",
    version="0.1.0"
)

# Request models
class SetRepositoryRequest(BaseModel):
    repo_url: str
    branch: str = "main"

class GetFileRequest(BaseModel):
    file_path: str

class ListFilesRequest(BaseModel):
    directory_path: str = ""

class SearchCodeRequest(BaseModel):
    query: str

class ErrorContextRequest(BaseModel):
    error_message: str
    file_path: Optional[str] = None

class MCPBridge:
    def __init__(self):
        self.mcp_process = None
        self.request_id = 0
        self.is_initialized = False
        self._lock = threading.Lock()
        self._start_mcp_server()
    
    def _start_mcp_server(self):
        """Start the MCP server process"""
        try:
            # Check if mcp_server.py exists
            if not os.path.exists('mcp_server.py'):
                raise FileNotFoundError("mcp_server.py not found in current directory")
            
            self.mcp_process = subprocess.Popen(
                ['python', 'mcp_server.py'],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1
            )
            
            # Check if process started successfully
            if self.mcp_process.poll() is not None:
                # Process died immediately, check stderr
                stderr_output = self.mcp_process.stderr.read()
                raise Exception(f"MCP server died immediately. Error: {stderr_output}")
            
            logger.info("MCP server process started successfully")
            # Initialize the MCP server
            self._initialize_mcp()
        except Exception as e:
            logger.error(f"Failed to start MCP server: {e}")
            if hasattr(self, 'mcp_process') and self.mcp_process:
                try:
                    stderr_output = self.mcp_process.stderr.read()
                    if stderr_output:
                        logger.error(f"MCP server stderr: {stderr_output}")
                except:
                    pass
            raise
    
    def _initialize_mcp(self):
        """Initialize the MCP server"""
        try:
            request = {
                "jsonrpc": "2.0",
                "id": self._get_next_id(),
                "method": "initialize",
                "params": {}
            }
            response = self._send_mcp_request(request)
            if response.get("result"):
                self.is_initialized = True
                logger.info("MCP server initialized successfully")
            else:
                logger.error(f"MCP initialization failed: {response}")
        except Exception as e:
            logger.error(f"MCP initialization error: {e}")
    
    def _get_next_id(self):
        """Get next request ID"""
        self.request_id += 1
        return self.request_id
    
    def _send_mcp_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Send request to MCP server and get response"""
        with self._lock:
            try:
                if not self.mcp_process or self.mcp_process.poll() is not None:
                    logger.warning("MCP process died, restarting...")
                    self._start_mcp_server()
                
                # Send request
                request_str = json.dumps(request) + '\n'
                self.mcp_process.stdin.write(request_str)
                self.mcp_process.stdin.flush()
                
                # Read response
                response_str = self.mcp_process.stdout.readline()
                if not response_str:
                    raise Exception("No response from MCP server")
                
                response = json.loads(response_str.strip())
                return response
                
            except Exception as e:
                logger.error(f"MCP communication error: {e}")
                raise HTTPException(status_code=500, detail=f"MCP server error: {str(e)}")
    
    async def call_mcp_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Call an MCP tool"""
        if not self.is_initialized:
            raise HTTPException(status_code=500, detail="MCP server not initialized")
        
        request = {
            "jsonrpc": "2.0",
            "id": self._get_next_id(),
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments
            }
        }
        
        response = self._send_mcp_request(request)
        
        if "error" in response:
            raise HTTPException(
                status_code=400, 
                detail=f"MCP tool error: {response['error']['message']}"
            )
        
        return response.get("result", {})
    
    def __del__(self):
        """Cleanup MCP process"""
        if self.mcp_process:
            self.mcp_process.terminate()
            self.mcp_process.wait()

# Global bridge instance
bridge = MCPBridge()

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "running",
        "service": "MCP GitHub Context Bridge",
        "mcp_initialized": bridge.is_initialized
    }

@app.get("/health")
async def health():
    """Detailed health check"""
    mcp_status = "running" if bridge.mcp_process and bridge.mcp_process.poll() is None else "stopped"
    
    # Get more debug info if stopped
    debug_info = {}
    if mcp_status == "stopped":
        if bridge.mcp_process:
            try:
                stderr_output = bridge.mcp_process.stderr.read()
                if stderr_output:
                    debug_info["mcp_error"] = stderr_output
            except:
                pass
        debug_info["mcp_server_file_exists"] = os.path.exists('mcp_server.py')
        debug_info["current_directory"] = os.getcwd()
    
    return {
        "status": "ok",
        "mcp_server": mcp_status,
        "mcp_initialized": bridge.is_initialized,
        "debug": debug_info
    }

@app.post("/repository/set")
async def set_repository(request: SetRepositoryRequest):
    """Set the GitHub repository to work with"""
    try:
        result = await bridge.call_mcp_tool("set_repository", {
            "repo_url": request.repo_url,
            "branch": request.branch
        })
        return {
            "success": True,
            "message": f"Repository set to {request.repo_url}",
            "data": result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/file/get")
async def get_file(request: GetFileRequest):
    """Get content of a specific file"""
    try:
        result = await bridge.call_mcp_tool("get_file", {
            "file_path": request.file_path
        })
        return {
            "success": True,
            "file_path": request.file_path,
            "data": result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/files/list")
async def list_files(request: ListFilesRequest):
    """List files in a directory"""
    try:
        result = await bridge.call_mcp_tool("list_files", {
            "directory_path": request.directory_path
        })
        return {
            "success": True,
            "directory": request.directory_path or "root",
            "data": result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/code/search")
async def search_code(request: SearchCodeRequest):
    """Search for code patterns in the repository"""
    try:
        result = await bridge.call_mcp_tool("search_code", {
            "query": request.query
        })
        return {
            "success": True,
            "query": request.query,
            "data": result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/error/context")
async def get_error_context(request: ErrorContextRequest):
    """Get relevant context for an error - main endpoint for RCA"""
    try:
        arguments = {"error_message": request.error_message}
        if request.file_path:
            arguments["file_path"] = request.file_path
            
        result = await bridge.call_mcp_tool("get_error_context", arguments)
        return {
            "success": True,
            "error_message": request.error_message,
            "file_path": request.file_path,
            "data": result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Convenience endpoints for RCA SDK

@app.post("/rca/analyze")
async def analyze_error(
    repo_url: str,
    error_message: str,
    file_path: Optional[str] = None,
    branch: str = "main"
):
    """One-shot RCA analysis - sets repo and gets error context"""
    try:
        # Set repository
        await bridge.call_mcp_tool("set_repository", {
            "repo_url": repo_url,
            "branch": branch
        })
        
        # Get error context
        arguments = {"error_message": error_message}
        if file_path:
            arguments["file_path"] = file_path
            
        result = await bridge.call_mcp_tool("get_error_context", arguments)
        
        return {
            "success": True,
            "analysis": {
                "repository": repo_url,
                "branch": branch,
                "error": error_message,
                "file_path": file_path,
                "context": result
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/tools")
async def list_available_tools():
    """List all available MCP tools"""
    try:
        request = {
            "jsonrpc": "2.0",
            "id": bridge._get_next_id(),
            "method": "tools/list",
            "params": {}
        }
        response = bridge._send_mcp_request(request)
        return {
            "success": True,
            "tools": response.get("result", {}).get("tools", [])
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)