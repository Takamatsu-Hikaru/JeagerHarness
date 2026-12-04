"""Local read-only dashboard and command-line dispatch."""

import argparse
import json
import sys
from pathlib import Path

from .paths import REPOSITORY, project_roots


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="mechharness workbench", description="打开本地机构工作台")
    parser.add_argument("--port", type=int, default=8765, help="本机监听端口")
    parser.add_argument("--project", type=Path, action="append", default=[], help="登记项目目录，可多次指定")
    sub = parser.add_subparsers(dest="action")
    send = sub.add_parser("dispatch", help="派发任务给 Codex")
    send.add_argument("--order", type=Path, required=True, help="任务说明文件")
    send.add_argument("--model", required=True, help="Codex 模型名称")
    send.add_argument("--effort", default="high", help="推理级别，默认 high")
    send.add_argument("--cd", type=Path, required=True, help="登记项目内的工作目录")
    send.add_argument("--title", help="任务标题，默认取说明文件的标题")
    send.add_argument("--project", type=Path, action="append", default=[], dest="extra_projects",
                      help="为此次派发登记项目目录")
    args = parser.parse_args(argv)
    try:
        projects = project_roots(REPOSITORY, args.project + getattr(args, "extra_projects", []))
        if args.action == "dispatch":
            from .dispatch import dispatch

            state = dispatch(projects, args.order, args.cd, args.model, args.effort, args.title)
            print(json.dumps(state, ensure_ascii=False))
            return 1 if state.get("error") else 0

        from .server import make_server

        if not 0 <= args.port <= 65535:
            raise ValueError("端口必须在 0 到 65535 之间")
        with make_server(REPOSITORY, projects, args.port) as server:
            print(f"工作台已启动 http://127.0.0.1:{server.server_port}/", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError) as exc:
        print(f"工作台出错：{exc}", file=sys.stderr)
        return 1
    return 0
