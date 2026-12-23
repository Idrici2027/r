"""Tool registration and authorization primitives for AGENT Z.

This module validates tool calls but deliberately does not invoke handlers. A
future executor must add isolation, cancellation, resource limits, and result
verification before any external side effect is allowed.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Mapping


class ToolError(ValueError):
    """Raised for invalid tool definitions or calls."""


class ToolRisk(StrEnum):
    LOCAL_READ = "local_read"
    LOCAL_WRITE = "local_write"
    EXTERNAL_SIDE_EFFECT = "external_side_effect"


@dataclass(frozen=True)
class ToolSpec:
    """Versioned declaration of a tool and its authorization boundary."""

    name: str
    version: str
    description: str
    required_arguments: tuple[str, ...] = ()
    allowed_arguments: tuple[str, ...] = ()
    risk: ToolRisk = ToolRisk.LOCAL_READ

    @classmethod
    def create(
        cls,
        name: str,
        version: str,
        description: str,
        *,
        required_arguments: tuple[str, ...] = (),
        allowed_arguments: tuple[str, ...] = (),
        risk: ToolRisk = ToolRisk.LOCAL_READ,
    ) -> ToolSpec:
        normalized_name = name.strip()
        normalized_version = version.strip()
        normalized_description = description.strip()
        required = tuple(item.strip() for item in required_arguments)
        allowed = tuple(item.strip() for item in allowed_arguments)
        if not normalized_name or not normalized_version or not normalized_description:
            raise ToolError("name, version, and description are required")
        if any(not item for item in required + allowed):
            raise ToolError("argument names must not be empty")
        if len(set(required)) != len(required) or len(set(allowed)) != len(allowed):
            raise ToolError("argument names must be unique")
        if not set(required).issubset(allowed):
            raise ToolError("required arguments must be allowed arguments")
        return cls(
            normalized_name,
            normalized_version,
            normalized_description,
            required,
            allowed,
            ToolRisk(risk),
        )


@dataclass(frozen=True)
class ToolCall:
    """A validated intent to call a registered tool."""

    tool_name: str
    tool_version: str
    arguments: dict[str, Any]
    requires_approval: bool


class ToolRegistry:
    """Registry that rejects ambiguous or unauthorized tool calls."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if spec.name in self._tools:
            raise ToolError(f"tool already registered: {spec.name}")
        self._tools[spec.name] = spec

    def get(self, name: str) -> ToolSpec:
        try:
            return self._tools[name]
        except KeyError as exc:
            raise ToolError(f"unknown tool: {name}") from exc

    def validate_call(
        self,
        name: str,
        arguments: Mapping[str, Any],
        *,
        approved: bool = False,
    ) -> ToolCall:
        spec = self.get(name)
        provided = dict(arguments)
        provided_names = set(provided)
        missing = set(spec.required_arguments) - provided_names
        unknown = provided_names - set(spec.allowed_arguments)
        if missing:
            raise ToolError(f"missing required argument: {sorted(missing)[0]}")
        if unknown:
            raise ToolError(f"unknown argument: {sorted(unknown)[0]}")
        requires_approval = spec.risk == ToolRisk.EXTERNAL_SIDE_EFFECT
        if requires_approval and not approved:
            raise ToolError(f"explicit approval required for tool: {spec.name}")
        return ToolCall(spec.name, spec.version, provided, requires_approval)

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._tools))
