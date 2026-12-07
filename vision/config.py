"""TOML options expanded through argparse, so CLI types/choices remain authoritative."""
import argparse
import sys
import tomllib
from pathlib import Path


def parse_args(parser, argv=None):
    parser.add_argument("--config", type=Path, help="TOML [options]; paths relative to working directory; CLI wins")
    argv = list(sys.argv[1:] if argv is None else argv)
    preliminary = argparse.ArgumentParser(add_help=False)
    preliminary.add_argument("--config", type=Path)
    config, _ = preliminary.parse_known_args(argv)
    defaults = []
    if config.config:
        try:
            document = tomllib.loads(config.config.read_text(encoding="utf-8"))
            if set(document) != {"options"} or not isinstance(document["options"], dict):
                raise ValueError("Config must contain only an [options] table")
            actions = {a.dest: a for a in parser._actions if a.dest not in {"help", "config"}}
            for key, value in document["options"].items():
                if key not in actions:
                    raise ValueError(f"Unknown config option: {key}")
                action = actions[key]
                option = action.option_strings[0]
                if isinstance(action, argparse._StoreTrueAction):
                    if not isinstance(value, bool):
                        raise ValueError(f"{key} must be a boolean")
                    if value:
                        defaults.append(option)
                elif isinstance(value, (str, int, float)) and not isinstance(value, bool):
                    defaults.append(f"{option}={value}")
                else:
                    raise ValueError(f"{key} must be a string or number")
        except (OSError, ValueError) as error:
            parser.error(str(error))
    return parser.parse_args(defaults + argv)
