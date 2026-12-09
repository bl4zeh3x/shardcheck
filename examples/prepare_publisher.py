"""Compatibility entry point for the original staging example."""
import sys

from shardcheck.cli import main
from shardcheck.publisher import prepare


if __name__ == '__main__':
    sys.exit(main(['stage', *sys.argv[1:]]))
