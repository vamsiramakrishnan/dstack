"""Implementation of the ``dstack_cli.py`` subcommands.

Topic modules (``audit``, ``blind``, ``framing`` ...) hold the logic and can be imported directly.
``dstack_commands.cli`` holds argument parsing and dispatch. Larger features live in the sibling ``dstack_*``
modules (cinema, darkroom, studio ...). Import with the ``scripts`` directory on ``sys.path``, as
``dstack_cli.py`` arranges.
"""

# The one place that states the version. pyproject.toml reads it from here.
__version__ = "9.0.0"
