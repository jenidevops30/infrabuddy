"""Safe, in-memory trace of Strands tool executions.

Only tool names, outcomes, and elapsed time are retained. Tool arguments and
AWS response payloads are deliberately excluded from the trace.
"""

from __future__ import annotations

from typing import Any


class ToolExecutionTrace:
    """Collect a per-invocation summary of tool execution events."""

    def __init__(self) -> None:
        self._events: list[dict[str, Any]] = []

    def register_hooks(self, registry: Any, **kwargs: Any) -> None:
        """Register reset and tool-completion callbacks with Strands."""
        from strands.hooks import AfterToolCallEvent, BeforeInvocationEvent

        registry.add_callback(BeforeInvocationEvent, self.reset)
        registry.add_callback(AfterToolCallEvent, self.after_tool_call)

    def reset(self, _event: Any) -> None:
        """Start a fresh trace for each user invocation."""
        self._events = []

    def after_tool_call(self, event: Any) -> None:
        """Record tool metadata without retaining arguments or returned data."""
        tool_use = getattr(event, "tool_use", {})
        tool_name = (
            tool_use.get("name", "unknown")
            if isinstance(tool_use, dict)
            else getattr(tool_use, "name", "unknown")
        )
        result = getattr(event, "result", None)
        if isinstance(result, Exception):
            status = "error"
        elif isinstance(result, dict):
            status = str(result.get("status", "success"))
        else:
            status = str(getattr(result, "status", "success"))

        duration = getattr(event, "duration", None)
        self._events.append(
            {
                "tool": str(tool_name),
                "status": status,
                "duration_ms": round(duration * 1000, 2)
                if isinstance(duration, (int, float))
                else None,
            }
        )

    def as_list(self) -> list[dict[str, Any]]:
        """Return a defensive copy suitable for a JSON incident report."""
        return [event.copy() for event in self._events]
