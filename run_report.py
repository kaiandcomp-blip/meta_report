#!/usr/bin/env python3
"""CLI로 리포트를 즉시 생성합니다."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.scheduler.scheduler import generate_report


def main():
    report_type = "weekly"
    if len(sys.argv) > 1 and sys.argv[1] in ("weekly", "monthly"):
        report_type = sys.argv[1]

    print(f"Meta 광고 {report_type} 리포트를 생성합니다...")
    path = generate_report(report_type)
    print(f"리포트가 생성되었습니다: {path}")


if __name__ == "__main__":
    main()
