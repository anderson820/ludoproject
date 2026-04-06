import random

class Dice:
    """Ludo dice implementation"""
    
    def roll(self) -> int:
        """Roll a six-sided die"""
        return random.randint(1, 6)
    
    def roll_multiple(self, count: int) -> list:
        """Roll multiple dice"""
        return [self.roll() for _ in range(count)]