from __future__ import annotations

import argparse
import os
import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the synthetic CampaignRelay report")
    parser.add_argument("--workspace", choices=("brushbeats", "unrelated"), default="brushbeats")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    os.environ["CAMPAIGNRELAY_DEFAULT_WORKSPACE"] = args.workspace
    print(f"CampaignRelay synthetic report: http://{args.host}:{args.port}/?workspace={args.workspace}")
    uvicorn.run("campaignrelay.app:app", host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
