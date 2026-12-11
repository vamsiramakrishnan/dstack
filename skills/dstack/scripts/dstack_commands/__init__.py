"""Implementation of the ``dstack_cli.py`` subcommands.

Topic modules (``audit``, ``blind``, ``collide`` ...) hold the logic and can be imported
directly. ``dstack_commands.cli`` holds argument parsing and dispatch. Larger feature areas
live in the sibling ``dstack_*`` modules (bridges, cinema, darkroom, studio ...), which the
CLI calls into. Import with the ``scripts`` directory on ``sys.path``, as ``dstack_cli.py``
arranges.
"""
