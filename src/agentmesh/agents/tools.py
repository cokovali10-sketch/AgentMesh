"""Встроенные инструменты агентов.

Безопасные, изолированные инструменты для типовых задач:
чтение файлов, веб-запросы, поиск в тексте, вычисления.
"""

from __future__ import annotations

import ast
import json
import operator
import re
from pathlib import Path

from agentmesh.mcp.tool_registry import ToolRegistry

# --- константы вынесены FORGE refactor ---
CONST_20000 = 20000


def register_builtins(registry: ToolRegistry, workspace: str = ".") -> None:
    """Зарегистрировать безопасные встроенные инструменты."""
    ws_root = Path(workspace).resolve()

    def read_file(path: str) -> str:
        p = (ws_root / path).resolve()
        if not p.is_relative_to(ws_root):
            return f"Доступ запрещён (вне workspace): {path}"
        if not p.is_file():
            return f"Файл не найден: {path}"
        text = p.read_text(encoding="utf-8", errors="replace")
        return text[:CONST_20000]

    def list_files(path: str = ".") -> str:
        p = (ws_root / path).resolve()
        if not p.is_relative_to(ws_root):
            return f"Доступ запрещён (вне workspace): {path}"
        if not p.is_dir():
            return f"Папка не найдена: {path}"
        entries = []
        for child in sorted(p.iterdir()):
            kind = "DIR" if child.is_dir() else "FILE"
            entries.append(f"{kind} {child.name}")
        return "\n".join(entries[:200])

    def search_text(pattern: str, text: str) -> str:
        try:
            matches = re.findall(rf"(?i){pattern}", text)
        except re.error as exc:
            return f"Некорректный regex: {exc}"
        return json.dumps(matches[:50], ensure_ascii=False)

    _bin_ops = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
    }
    _unary_ops = {
        ast.UAdd: operator.pos,
        ast.USub: operator.neg,
    }

    def _eval_node(node: ast.AST) -> int | float:
        if isinstance(node, ast.Expression):
            return _eval_node(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _bin_ops:
            return _bin_ops[type(node.op)](_eval_node(node.left), _eval_node(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _unary_ops:
            return _unary_ops[type(node.op)](_eval_node(node.operand))
        raise ValueError(f"Неподдерживаемое выражение: {ast.dump(node)}")

    def calculate(expression: str) -> str:
        if not expression or not expression.strip():
            return "Пустое выражение"
        try:
            tree = ast.parse(expression.strip(), mode="eval")
            return str(_eval_node(tree))
        except Exception as exc:  # noqa: BLE001
            return f"Ошибка: {exc}"

    async def http_get(url: str, timeout: float = 10.0) -> str:
        import httpx

        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            resp = await client.get(url)
            return resp.text[:CONST_20000]

    registry.register(
        "read_file",
        read_file,
        "Читает содержимое текстового файла",
        {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
    )
    registry.register(
        "list_files",
        list_files,
        "Список файлов в папке",
        {"type": "object", "properties": {"path": {"type": "string"}}},
    )
    registry.register(
        "search_text",
        search_text,
        "Ищет regex в тексте",
        {
            "type": "object",
            "properties": {"pattern": {"type": "string"}, "text": {"type": "string"}},
            "required": ["pattern", "text"],
        },
    )
    registry.register(
        "calculate",
        calculate,
        "Вычисляет арифметическое выражение",
        {"type": "object", "properties": {"expression": {"type": "string"}}, "required": ["expression"]},
    )
    registry.register(
        "http_get",
        http_get,
        "Выполняет HTTP GET-запрос и возвращает текст ответа",
        {
            "type": "object",
            "properties": {"url": {"type": "string"}, "timeout": {"type": "number"}},
            "required": ["url"],
        },
    )
