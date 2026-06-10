import json
import os
import uuid
from typing import List, Dict, Optional, Any

class NarrativeStack:
    """
    Manages a stack of narrative snapshots for context tracking.
    Persists data to a JSON file.
    """
    def __init__(self):
        self._stack: List[Dict[str, Any]] = []

    def push(self, snapshot: Dict[str, Any]) -> None:
        """Push a new snapshot onto the stack."""
        self._stack.append(snapshot)

    def pop(self) -> Optional[Dict[str, Any]]:
        """Remove and return the top snapshot from the stack."""
        if not self._stack:
            return None
        return self._stack.pop()

    def peek(self) -> Optional[Dict[str, Any]]:
        """Return the top snapshot without removing it."""
        if not self._stack:
            return None
        return self._stack[-1]

    def save(self, path: str) -> None:
        """Save the current stack to a JSON file."""
        try:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(self._stack, f, indent=2, ensure_ascii=False)
        except IOError as e:
            print(f"Error saving NarrativeStack to {path}: {e}")

    def load(self, path: str) -> None:
        """Load the stack from a JSON file."""
        if not os.path.exists(path):
            self._stack = []
            return
            
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, list):
                    self._stack = data
                else:
                    print(f"Warning: Data in {path} is not a list. Initializing empty stack.")
                    self._stack = []
        except (IOError, json.JSONDecodeError) as e:
            print(f"Error loading NarrativeStack from {path}: {e}")
            self._stack = []

class TodoList:
    """
    Manages a list of todo items.
    Persists data to a JSON file.
    """
    def __init__(self):
        self._todos: List[Dict[str, Any]] = []

    def add(self, todo: Dict[str, Any]) -> str:
        """
        Add a new todo item.
        Returns the ID of the added item.
        """
        if 'id' not in todo:
            todo['id'] = str(uuid.uuid4())
        
        # Ensure default fields
        if 'status' not in todo:
            todo['status'] = 'pending'
        if 'priority' not in todo:
            todo['priority'] = 'medium'
            
        self._todos.append(todo)
        return todo['id']

    def get_pending(self) -> List[Dict[str, Any]]:
        """Return a list of all pending todo items."""
        return [todo for todo in self._todos if todo.get('status') == 'pending']

    def complete(self, todo_id: str) -> bool:
        """
        Mark a todo item as completed.
        Returns True if found and updated, False otherwise.
        """
        for todo in self._todos:
            if todo.get('id') == todo_id:
                todo['status'] = 'completed'
                return True
        return False

    def save(self, path: str) -> None:
        """Save the todo list to a JSON file."""
        try:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(self._todos, f, indent=2, ensure_ascii=False)
        except IOError as e:
            print(f"Error saving TodoList to {path}: {e}")

    def load(self, path: str) -> None:
        """Load the todo list from a JSON file."""
        if not os.path.exists(path):
            self._todos = []
            return
            
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, list):
                    self._todos = data
                else:
                    print(f"Warning: Data in {path} is not a list. Initializing empty list.")
                    self._todos = []
        except (IOError, json.JSONDecodeError) as e:
            print(f"Error loading TodoList from {path}: {e}")
            self._todos = []

class KnowledgeBase:
    """
    A stub implementation for a Knowledge Base.
    """
    def __init__(self, storage_path: str = "knowledge_base.txt"):
        self.storage_path = storage_path

    def query(self, text: str) -> str:
        """
        Query the knowledge base.
        Returns a mock string for MVP.
        """
        # MVP mock implementation
        return f"Mock result for query: {text}"

    def add_fact(self, fact: str) -> None:
        """
        Add a fact to the knowledge base.
        Appends to a text file for MVP.
        """
        try:
            with open(self.storage_path, 'a', encoding='utf-8') as f:
                f.write(f"{fact}\n")
        except IOError as e:
            print(f"Error adding fact to KnowledgeBase at {self.storage_path}: {e}")
