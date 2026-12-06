"""Create the sample data files in backend/data.

    python scripts/seed_data.py           # only files that are missing
    python scripts/seed_data.py --reset   # rebuild everything (discards changes)
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import seed  # noqa: E402
from app.config import get_settings  # noqa: E402

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="overwrite existing data files")
    args = parser.parse_args()
    written = seed.ensure_data(reset=args.reset)
    where = get_settings().resolved_data_dir
    print(f"Wrote {', '.join(written)} in {where}" if written else f"Data already present in {where} (use --reset to rebuild)")
