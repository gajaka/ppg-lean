"""Entry point for the large posting-batch scenario, using only the stdlib."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.run_batch_revalidation import main  # noqa: E402

if __name__ == "__main__":
    main()
