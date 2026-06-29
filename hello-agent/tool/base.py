from typing import Any,Dict,Callable,Optional
from dataclasses import dataclass

@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: Dict[str, Any]
    func: Callable[..., Any]


@dataclass
class ToolResult:
    ok: bool
    content: str
    error: Optional[str] = None