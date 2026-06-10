from abc import ABC, abstractmethod
from typing import Dict, Any
from src.llm import DashScopeLLM

class BaseAgent(ABC):
    def __init__(self, llm: DashScopeLLM):
        self.llm = llm

    @abstractmethod
    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Executes the agent's logic.
        
        Args:
            context (Dict[str, Any]): The context/input data for the agent.
            
        Returns:
            Dict[str, Any]: The result of the agent's execution.
        """
        pass
