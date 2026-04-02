"""Allow ``python -m agent`` as an alias for ``python -m agent.main``."""

from agent.main import main

if __name__ == "__main__":
    main()
