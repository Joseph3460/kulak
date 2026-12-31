"""AppImage'ın başlangıç noktası."""

import sys

from kulak.paket import ortami_duzelt

ortami_duzelt()

from kulak.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
