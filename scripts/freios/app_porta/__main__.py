import sys

from scripts.freios.app_porta.servico import principal

if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
