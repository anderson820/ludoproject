from app.services.game_engine import GameEngine
from app.services.game_service import GameService
from app.state.memory_store import MemoryStore


memory_store = MemoryStore()
game_engine = GameEngine()
game_service = GameService(game_engine, memory_store)


def get_game_service() -> GameService:
    return game_service
