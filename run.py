#!/usr/bin/env python3
"""CLI para recolectar casos de uso de IA o iniciar el servidor web."""

import argparse
import json
import uvicorn

from collector.pipeline import run_radar_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Radar de Casos de Uso de IA")
    sub = parser.add_subparsers(dest="command", required=True)

    p_col = sub.add_parser("collect", help="Recolecta casos de uso desde YouTube, blogs globales y Perú/Latam")
    p_col.add_argument("--days", type=int, default=21)

    p_srv = sub.add_parser("serve", help="Inicia el servidor web")
    p_srv.add_argument("--host", default="127.0.0.1")
    p_srv.add_argument("--port", type=int, default=8000)

    args = parser.parse_args()
    if args.command == "collect":
        print(json.dumps(run_radar_pipeline(days_back=args.days), indent=2, ensure_ascii=False))
    elif args.command == "serve":
        uvicorn.run("server:app", host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
