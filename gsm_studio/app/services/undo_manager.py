"""
undo_manager.py
===============
Generic command-pattern undo/redo stack. Each Command is a pair of
zero-argument callables (do, undo); the manager itself has no knowledge
of what a command actually mutates.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List


@dataclass
class Command:
    """A single undoable action."""

    label: str
    do: Callable[[], None]
    undo: Callable[[], None]


class UndoManager:
    """Maintains undo/redo stacks and executes Command objects through them."""

    def __init__(self) -> None:
        self._undo_stack: List[Command] = []
        self._redo_stack: List[Command] = []

    def execute(self, command: Command) -> None:
        """Run a command's `do` action and push it onto the undo stack."""
        command.do()
        self._undo_stack.append(command)
        self._redo_stack.clear()

    def undo(self) -> None:
        if not self._undo_stack:
            return
        command = self._undo_stack.pop()
        command.undo()
        self._redo_stack.append(command)

    def redo(self) -> None:
        if not self._redo_stack:
            return
        command = self._redo_stack.pop()
        command.do()
        self._undo_stack.append(command)

    def can_undo(self) -> bool:
        return bool(self._undo_stack)

    def can_redo(self) -> bool:
        return bool(self._redo_stack)

    def clear(self) -> None:
        self._undo_stack.clear()
        self._redo_stack.clear()
