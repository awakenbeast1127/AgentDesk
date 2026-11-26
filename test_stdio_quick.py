import sys
import anyio
from mcp.client.stdio import stdio_client, StdioServerParameters

params = StdioServerParameters(command=sys.executable, args=["-c", "print('hello')"])

async def main():
    print("Before context", flush=True)
    async with stdio_client(params) as streams:
        print("Inside context", flush=True)

if __name__ == "__main__":
    anyio.run(main)
