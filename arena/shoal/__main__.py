"""Standard Hearts Arena line protocol, native Python entry point."""
from hearts.arena import run
from .shoal import make

if __name__ == '__main__':
    run(lambda seed: make())
