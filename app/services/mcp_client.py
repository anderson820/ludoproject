import httpx
import json
import os
from typing import Dict, Any, Optional
from urllib.parse import urlsplit, urlunsplit

from app.core.config import settings

class MCPClient:
    """Client for MCP (Model Context Protocol) integration"""
    
    def __init__(self, mcp_config_path: Optional[str] = None):
        self.mcp_config_path = mcp_config_path or os.path.join(os.getcwd(), ".mcp.json")
        self.base_url = self._load_mcp_server_url()
        self.session_id = None
        self.session_initialized = False
        
        # Set up headers with API key for authentication and proper Accept header for MCP
        headers = {
            "Accept": "application/json, text/event-stream"
        }
        if settings.MCP_API_KEY:
            headers["Authorization"] = f"Bearer {settings.MCP_API_KEY}"
        self.client = httpx.AsyncClient(headers=headers)

    def _candidate_urls(self) -> list[str]:
        """Build MCP endpoint candidates without duplicating existing path segments."""
        base_url = self.base_url.rstrip("/")
        parsed = urlsplit(base_url)
        origin = urlunsplit((parsed.scheme, parsed.netloc, "", "", "")).rstrip("/")

        candidates = [base_url]
        if origin:
            candidates.extend([
                f"{origin}/mcp",
                f"{origin}/jsonrpc",
                f"{origin}/api/jsonrpc",
            ])
        if origin and parsed.path not in ("", "/"):
            candidates.append(origin)

        unique_candidates = []
        seen = set()
        for candidate in candidates:
            if candidate not in seen:
                seen.add(candidate)
                unique_candidates.append(candidate)
        return unique_candidates
    
    def _load_mcp_server_url(self) -> str:
        """Load MCP server URL from .mcp.json configuration"""
        try:
            with open(self.mcp_config_path, 'r') as f:
                config = json.load(f)
            
            # Get the first MCP server URL from the config
            mcp_servers = config.get("mcpServers", {})
            if mcp_servers:
                first_server = next(iter(mcp_servers.values()))
                if isinstance(first_server, dict) and "url" in first_server:
                    return first_server["url"]
                elif isinstance(first_server, str):
                    return first_server
            
            # Fallback to settings if .mcp.json doesn't have valid config
            return settings.MCP_SERVER_URL
            
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            # Fallback to settings if .mcp.json is not found or invalid
            return settings.MCP_SERVER_URL
    
    async def _parse_sse_response(self, response: httpx.Response) -> Dict[str, Any]:
        """Parse Server-Sent Events response from MCP server"""
        if response.headers.get("content-type") == "text/event-stream":
            # Parse SSE format: "event: message\ndata: {json}\n\n"
            text = response.text.strip()
            if text.startswith("event: message"):
                # Extract the data line
                lines = text.split("\n")
                for line in lines:
                    if line.startswith("data: "):
                        json_data = line[6:]  # Remove "data: " prefix
                        try:
                            return json.loads(json_data)
                        except json.JSONDecodeError:
                            raise Exception(f"Invalid JSON in SSE data: {json_data}")
            raise Exception(f"Unexpected SSE format: {text}")
        else:
            # Regular JSON response
            return response.json()

    async def initialize_session(self) -> bool:
        """Initialize a session with the MCP server using JSON-RPC protocol"""
        if self.session_initialized:
            return True
            
        try:
            # MCP protocol uses JSON-RPC 2.0 format
            jsonrpc_payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {},
                        "resources": {},
                        "prompts": {}
                    },
                    "clientInfo": {
                        "name": "ludo-backend",
                        "version": "1.0.0"
                    }
                }
            }
            
            for url in self._candidate_urls():
                try:
                    print(f"Trying MCP initialize at: {url}")
                    
                    response = await self.client.post(url, json=jsonrpc_payload)
                    print(f"Response status: {response.status_code}")
                    
                    if response.status_code == 200:
                        response_data = await self._parse_sse_response(response)
                        print(f"Parsed response: {response_data}")
                        
                        if "result" in response_data:
                            # MCP server initialized successfully
                            self.session_initialized = True
                            # Extract session ID from headers if available
                            session_id = response.headers.get("mcp-session-id")
                            if session_id:
                                self.session_id = session_id
                                self.client.headers["mcp-session-id"] = session_id
                            return True
                        elif "error" in response_data:
                            print(f"MCP error: {response_data['error']}")
                            continue
                            
                except Exception as e:
                    print(f"Error at {url}: {str(e)}")
                    continue
                    
            return False
            
        except Exception as e:
            print(f"Session initialization failed: {str(e)}")
            return False
    
    async def ensure_session(self) -> bool:
        """Ensure a session is initialized, initialize if needed"""
        if not self.session_initialized:
            return await self.initialize_session()
        return True
    
    async def suggest_move(self, game_state: Dict[str, Any], player_id: str) -> Dict[str, Any]:
        """Get move suggestion from MCP bot using JSON-RPC"""
        # Ensure session is initialized
        if not await self.ensure_session():
            raise Exception("Failed to initialize MCP session")
            
        # Use tools/call method for move suggestions
        jsonrpc_payload = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "suggest_ludo_move",
                "arguments": {
                    "game_state": game_state,
                    "player_id": player_id
                }
            }
        }
        
        for url in self._candidate_urls():
            try:
                response = await self.client.post(url, json=jsonrpc_payload)
                
                if response.status_code == 200:
                    response_data = await self._parse_sse_response(response)
                    if "result" in response_data:
                        result = response_data["result"]
                        if isinstance(result, dict) and result.get("isError"):
                            raise Exception(json.dumps(result))
                        return result
                    elif "error" in response_data:
                        print(f"MCP tool error: {response_data['error']}")
                        continue
                        
            except Exception as e:
                print(f"Error calling suggest_move at {url}: {str(e)}")
                continue
        
        raise Exception("Failed to get move suggestion from MCP server")
    
    async def analyze_game(self, game_state: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze game state using MCP with JSON-RPC"""
        # Ensure session is initialized
        if not await self.ensure_session():
            raise Exception("Failed to initialize MCP session")
            
        # Use tools/call method for game analysis
        jsonrpc_payload = {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "analyze_ludo_game",
                "arguments": {
                    "game_state": game_state
                }
            }
        }
        
        for url in self._candidate_urls():
            try:
                response = await self.client.post(url, json=jsonrpc_payload)
                
                if response.status_code == 200:
                    response_data = await self._parse_sse_response(response)
                    if "result" in response_data:
                        result = response_data["result"]
                        if isinstance(result, dict) and result.get("isError"):
                            raise Exception(json.dumps(result))
                        return result
                    elif "error" in response_data:
                        print(f"MCP tool error: {response_data['error']}")
                        continue
                        
            except Exception as e:
                print(f"Error calling analyze_game at {url}: {str(e)}")
                continue
        
        raise Exception("Failed to analyze game from MCP server")
    
    async def get_status(self) -> Dict[str, Any]:
        """Get MCP server status using JSON-RPC"""
        # Ensure session is initialized
        if not await self.ensure_session():
            raise Exception("Failed to initialize MCP session")
            
        # Try to get server status - some MCP servers might support this
        jsonrpc_payload = {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "status",
            "params": {}
        }
        
        for url in self._candidate_urls():
            try:
                response = await self.client.post(url, json=jsonrpc_payload)
                
                if response.status_code == 200:
                    response_data = await self._parse_sse_response(response)
                    if "result" in response_data:
                        return response_data["result"]
                    elif "error" in response_data:
                        print(f"MCP status error: {response_data['error']}")
                        continue
                        
            except Exception as e:
                print(f"Error getting status at {url}: {str(e)}")
                continue
        
        # Fallback: return basic connectivity info
        return {
            "status": "connected",
            "session_initialized": self.session_initialized,
            "server_url": self.base_url,
            "session_id": self.session_id
        }
    
    async def get_config(self) -> Dict[str, Any]:
        """Get MCP configuration info"""
        return {
            "base_url": self.base_url,
            "candidate_urls": self._candidate_urls(),
            "config_path": self.mcp_config_path,
            "config_loaded": os.path.exists(self.mcp_config_path)
        }
