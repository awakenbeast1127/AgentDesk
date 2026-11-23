import ast
import operator
import sys
import argparse
import asyncio
from datetime import datetime, timezone
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

# Create standard MCP server instance
server = MCPServer("AgentDesk-Test-Server")

# Safe math operator mapping
_SAFE_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

def _eval_node(node):
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError(f"Unsupported constant type: {type(node.value)}")
    elif isinstance(node, ast.BinOp):
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        op_type = type(node.op)
        if op_type in _SAFE_OPERATORS:
            return _SAFE_OPERATORS[op_type](left, right)
        raise ValueError(f"Unsupported operator: {op_type}")
    elif isinstance(node, ast.UnaryOp):
        operand = _eval_node(node.operand)
        op_type = type(node.op)
        if op_type in _SAFE_OPERATORS:
            return _SAFE_OPERATORS[op_type](operand)
        raise ValueError(f"Unsupported operator: {op_type}")
    else:
        raise ValueError(f"Unsupported expression construct: {type(node)}")

def safe_math_eval(expr: str) -> float | int:
    """Safely evaluates an arithmetic expression using AST parsing without eval()."""
    parsed = ast.parse(expr, mode='eval')
    return _eval_node(parsed.body)

@server.tool()
def calculate(expression: str) -> str:
    """
    Safely evaluate an arithmetic expression (e.g. '42 * 97', '100 / 4 + 7').
    Supports +, -, *, /, //, %, ** and parentheses.
    """
    try:
        result = safe_math_eval(expression)
        return str(result)
    except Exception as e:
        return f"Error evaluating expression: {e}"

@server.tool()
def get_current_time(timezone_name: str = "UTC") -> str:
    """
    Retrieve current date and time in ISO 8601 format.
    Defaults to UTC timezone.
    """
    now = datetime.now(timezone.utc)
    return now.isoformat()

@server.tool()
def echo(message: str) -> str:
    """
    Echo back the provided message to test MCP client-server connectivity.
    """
    return f"AgentDesk Echo: {message}"

def get_test_mcp_app():
    """Returns a Starlette ASGI app configured for Streamable HTTP transport."""
    sec = TransportSecuritySettings(enable_dns_rebinding_protection=False)
    return server.streamable_http_app(transport_security=sec)

def main():
    parser = argparse.ArgumentParser(description="AgentDesk Standalone Test MCP Server")
    parser.add_argument("--http", action="store_true", help="Run as Streamable HTTP server")
    parser.add_argument("--port", type=int, default=8001, help="Port for HTTP server (default 8001)")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host for HTTP server")
    args = parser.parse_args()

    if args.http:
        sec = TransportSecuritySettings(enable_dns_rebinding_protection=False)
        asyncio.run(
            server.run_streamable_http_async(
                host=args.host,
                port=args.port,
                streamable_http_path="/mcp",
                transport_security=sec
            )
        )
    else:
        asyncio.run(server.run_stdio_async())

if __name__ == "__main__":
    main()
