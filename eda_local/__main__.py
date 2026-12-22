"""Run a loopback-only Streamlit server from an installed wheel."""
import argparse
import os
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description="Open EDA Local in your browser.")
    parser.add_argument("source", nargs="?", type=Path,
                        help="Optional local CSV, Parquet file or folder to scan")
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--headless", action="store_true", help="Do not open a browser")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Choose a port between 1 and 65535")
    os.environ.pop("EDA_LOCAL_SOURCE", None)
    if args.source:
        path = args.source.expanduser().resolve()
        if not path.is_dir() and not (path.is_file() and path.suffix.lower() in {".csv", ".parquet"}):
            parser.error("Choose an existing CSV, Parquet file or folder")
        os.environ["EDA_LOCAL_SOURCE"] = str(path)
    command = [
        sys.executable, "-m", "streamlit", "run", str(Path(__file__).with_name("app.py")),
        "--server.address=127.0.0.1", "--browser.serverAddress=127.0.0.1",
        f"--server.port={args.port}", f"--server.headless={str(args.headless).lower()}",
        "--browser.gatherUsageStats=false", "--server.fileWatcherType=none",
    ]
    os.execv(sys.executable, command)


if __name__ == "__main__":
    main()
