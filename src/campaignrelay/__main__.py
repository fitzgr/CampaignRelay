from __future__ import annotations

import argparse
import os
import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the synthetic CampaignRelay report")
    parser.add_argument("--workspace", choices=("brushbeats", "unrelated"), default="brushbeats")
    parser.add_argument("--ga4-mode", choices=("fixture", "live"), default="fixture",
                        help="Use synthetic fixtures or opt-in read-only GA4 for BrushBeats Dev")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.ga4_mode == "live" and args.workspace != "brushbeats":
        parser.error("--ga4-mode live is restricted to --workspace brushbeats")
    os.environ["CAMPAIGNRELAY_DEFAULT_WORKSPACE"] = args.workspace
    os.environ["CAMPAIGNRELAY_GA4_MODE"] = args.ga4_mode
    print(f"CampaignRelay {args.ga4_mode} report: http://{args.host}:{args.port}/?workspace={args.workspace}")
    uvicorn.run("campaignrelay.app:app", host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
