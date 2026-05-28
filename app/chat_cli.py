from __future__ import annotations

import argparse
import asyncio

from m01_llm.agent import LocalAgent
from m01_llm.config import load_settings
from m01_llm.rag import RagIndex


async def main() -> None:
    parser = argparse.ArgumentParser(description="M01 CLI chat against M03 llama.cpp")
    parser.add_argument("message", nargs="+", help="User message")
    parser.add_argument("--no-rag", action="store_true", help="Disable RAG")
    parser.add_argument("--no-tools", action="store_true", help="Disable MCP tools")
    parser.add_argument("--top-k", type=int, default=None, help="RAG chunks to retrieve")
    args = parser.parse_args()

    settings = load_settings()
    rag = RagIndex(settings)
    agent = LocalAgent(settings, rag)
    result = await agent.chat(
        " ".join(args.message),
        use_rag=not args.no_rag,
        use_tools=not args.no_tools,
        top_k=args.top_k,
    )

    print("\nANSWER\n======")
    print(result.answer)

    if result.sources:
        print("\nSOURCES\n=======")
        for source in result.sources:
            print(f"- {source.source}#{source.chunk_index} distance={source.distance}")

    if result.tool_events:
        print("\nTOOLS\n=====")
        for event in result.tool_events:
            print(f"- {event['name']} {event['arguments']}")


if __name__ == "__main__":
    asyncio.run(main())
