from __future__ import annotations

import argparse
from pathlib import Path

from .config import WorkflowConfig
from .custom_workflow_app import CustomWorkflowApp
from .local_demo_server import DemoFixtureServer


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the synthetic community workshop pipeline.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run the end-to-end workflow.")
    run_parser.add_argument("--browser-mode", choices=["auto", "required", "snapshot"], default="auto")
    run_parser.add_argument("--base-url", default=None, help="Optional pre-running base URL for the demo sites.")
    run_parser.add_argument("--report-path", default=None, help="Optional report output path.")

    serve_parser = subparsers.add_parser("serve-fixtures", help="Serve the synthetic fixture sites for manual inspection.")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", default=8787, type=int)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "serve-fixtures":
        server = DemoFixtureServer(host=args.host, port=args.port)
        with server:
            print(f"Serving synthetic fixtures at {server.base_url}")
            try:
                assert server._server is not None
                server._server.serve_forever()
            except KeyboardInterrupt:
                pass
        return 0

    report_path = Path(args.report_path) if args.report_path else None
    config = WorkflowConfig(
        browser_mode=args.browser_mode,
        base_url=args.base_url,
        report_path=report_path or WorkflowConfig().report_path,
        run_embedded_server=args.base_url is None,
    )
    app = CustomWorkflowApp(config=config)
    result = app.run()
    print(f"Wrote {result.csv_path}")
    print(f"Wrote {result.json_path}")
    print(f"Wrote {result.report_path}")
    if result.runtime_gaps:
        for runtime_gap in result.runtime_gaps:
            print(f"Runtime gap: {runtime_gap}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
