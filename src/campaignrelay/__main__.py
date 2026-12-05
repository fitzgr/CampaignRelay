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
    if args.ga4_mode == "live" and args.host not in ("127.0.0.1", "::1"):
        parser.error("Live GA4 is available only on the loopback interface")
    os.environ["CAMPAIGNRELAY_DEFAULT_WORKSPACE"] = args.workspace
    os.environ["CAMPAIGNRELAY_GA4_MODE"] = args.ga4_mode
    address = f"[{args.host}]" if ":" in args.host else args.host
    print(f"CampaignRelay {args.ga4_mode} analytics: http://{address}:{args.port}/analytics")
    uvicorn.run(
        "campaignrelay.app:app", host=args.host, port=args.port,
        log_level="warning", proxy_headers=False, access_log=False,
    )


if __name__ == "__main__":
    main()
