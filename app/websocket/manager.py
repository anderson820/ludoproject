from fastapi import WebSocket, WebSocketDisconnect
from typing import Dict, List, Set
import json

class ConnectionManager:
    """WebSocket connection manager for real-time game updates"""
    
    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}
    
    async def connect(self, websocket: WebSocket, game_id: str):
        """Connect a WebSocket to a game room"""
        await websocket.accept()
        
        if game_id not in self.active_connections:
            self.active_connections[game_id] = set()
        
        self.active_connections[game_id].add(websocket)
    
    def disconnect(self, websocket: WebSocket, game_id: str):
        """Disconnect a WebSocket from a game room"""
        if game_id in self.active_connections:
            self.active_connections[game_id].discard(websocket)
            
            if not self.active_connections[game_id]:
                del self.active_connections[game_id]
        
    async def broadcast_to_game(self, game_id: str, message: dict):
        """Broadcast message to all players in a game"""
        if game_id not in self.active_connections:
            return
        
        disconnected = set()
        for websocket in self.active_connections[game_id]:
            try:
                await websocket.send_json(message)
            except WebSocketDisconnect:
                disconnected.add(websocket)
        
        # Clean up disconnected websockets
        for websocket in disconnected:
            self.active_connections[game_id].discard(websocket)
        
    async def send_to_player(self, game_id: str, player_id: str, message: dict):
        """Send message to specific player in a game"""
        # This would require tracking player-websocket mapping
        # For now, broadcast to game
        await self.broadcast_to_game(game_id, message)

manager = ConnectionManager()