from fastapi import HTTPException

class LudoException(Exception):
    """Base exception for Ludo game errors"""
    pass

class GameNotFoundException(LudoException):
    pass

class InvalidMoveException(LudoException):
    pass

class PlayerNotFoundException(LudoException):
    pass

class GameFullException(LudoException):
    pass

def raise_http_exception(status_code: int, detail: str):
    raise HTTPException(status_code=status_code, detail=detail)