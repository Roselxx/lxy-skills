#!/usr/bin/env python3
"""One-shot enterprise QA query for Cursor agent invocation."""
from __future__ import annotations

import sys
from pathlib import Path


def find_project_root() -> Path:
    here = Path(__file__).resolve()
    for parent in [here.parent, *here.parents]:
        if (parent / "qa_skill").is_dir() and (parent / "schema.sql").exists():
            return parent
    raise SystemExit(
        "enterprise-qa-data root not found (need qa_skill/ and schema.sql)"
    )


def main() -> None:
    if len(sys.argv) < 2:
        print('Usage: python ask.py "your question"', file=sys.stderr)
        sys.exit(2)

    root = find_project_root()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    question = " ".join(sys.argv[1:]).strip()
    if not question:
        print("Question must not be empty.", file=sys.stderr)
        sys.exit(2)

    from qa_skill.main import EnterpriseQA

    qa = EnterpriseQA()
    init_msg = qa.initialize()
    if "失败" in init_msg:
        print(init_msg, file=sys.stderr)

    try:
        print(qa.ask(question))
    finally:
        qa.close()


if __name__ == "__main__":
    main()
