# -*- coding: utf-8 -*-
"""數字 DNA 分析器（主進入點）：數字能量分析與幸運數字推薦。

    py main.py                    # 自動開啟 http://localhost:8765
    py main.py --port 9000        # 指定埠
    py main.py --host 0.0.0.0     # 讓同一個 Wi-Fi 的手機也能連線
    py main.py --no-browser       # 不要自動開啟瀏覽器

程式碼都在 number_dna/ 套件，外層只留進入點與執行期讀寫的 data/、
resources/、logs/。
"""

from __future__ import annotations

import argparse

from number_dna.analyze_app import add_server_arguments, run_server
from number_dna.log_provider import init_log


def main() -> None:
    parser = argparse.ArgumentParser(description="數字 DNA 分析器")
    add_server_arguments(parser)
    parser.add_argument("--no-browser", action="store_true", help="不要自動開啟瀏覽器")
    args = parser.parse_args()

    init_log()
    run_server(args.host, args.port, open_browser=not args.no_browser)


if __name__ == "__main__":
    main()
