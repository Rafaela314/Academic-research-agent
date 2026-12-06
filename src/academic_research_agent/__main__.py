"""CLI entry: python -m academic_research_agent \"question\"."""

from __future__ import annotations

import argparse
import sys

from academic_research_agent.agent import run
from academic_research_agent.config import get_settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Academic Research Agent (PoC: OpenAlex + Crossref)"
    )
    parser.add_argument("question", help="Research question to explore")
    args = parser.parse_args(argv)

    settings = get_settings()
    result = run(args.question, settings=settings)
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
