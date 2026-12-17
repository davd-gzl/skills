#!/usr/bin/env python3
"""Record or count the unsettled review cells beside a runner's result.json."""
import argparse
import json
import os
from pathlib import Path
import re
import tempfile


def read_record(path, *, optional=False):
    if path.is_symlink():
        raise ValueError(f"{path} is a symlink")
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        if optional:
            return None
        raise
    if not isinstance(record, dict):
        raise ValueError(f"{path} must hold a JSON object")
    return record


def cells_of(record, field):
    cells = record.get(field)
    if cells is None:
        return []
    if not isinstance(cells, list) or any(not isinstance(cell, dict) for cell in cells):
        raise ValueError(f"{field} must hold a list of cells")
    return cells


def without_settlement(cell):
    return {key: value for key, value in cell.items() if key != "settled"}


def cell_key(cell):
    return json.dumps(without_settlement(cell), sort_keys=True)


def is_commit(head):
    return isinstance(head, str) and re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", head) is not None


def settlements(ledger, head):
    if not is_commit(head) or ledger is None or ledger.get("head") != head:
        return {}
    known = {}
    for cell in cells_of(ledger, "cells"):
        note = cell.get("settled")
        if isinstance(note, str) and note.strip():
            known[cell_key(cell)] = note
    return known


def write_ledger(path, ledger):
    fd, temporary = tempfile.mkstemp(prefix=".thin.", dir=path.parent)
    tmp = Path(temporary)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            json.dump(ledger, output, indent=2, ensure_ascii=False)
            output.write("\n")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument("--write", metavar="HEAD", help="update thin.json for this completed head")
    parser.add_argument("--head", help="require settlements to match this posting commit")
    args = parser.parse_args()
    destination = args.result.with_name("thin.json")
    try:
        result = read_record(args.result)
        head = result.get("sha")
        if head is not None and not isinstance(head, str):
            raise ValueError("result.sha must hold a commit")
        thin = cells_of(result, "thin")
        if args.write is None:
            if not thin or (args.head is not None and args.head != head):
                print(len(thin))
                return
            known = settlements(read_record(destination, optional=True), head)
            print(sum(cell_key(cell) not in known for cell in thin))
            return
        if head != args.write or not is_commit(head) or result.get("stopped"):
            raise ValueError(f"{args.result} is not a completed result for {args.write}")
        previous = read_record(destination, optional=True)
        known = settlements(previous, head)
        if not thin and previous is None:
            return
        carried = {}
        for cell in thin:
            record = without_settlement(cell)
            key = cell_key(record)
            if key in known:
                record["settled"] = known[key]
            carried[key] = record
        for key, note in known.items():
            if key not in carried:
                carried[key] = {**json.loads(key), "settled": note}
        ledger = previous if previous and previous.get("head") == head else {}
        write_ledger(destination, {**ledger, "head": head, "cells": list(carried.values())})
    except (OSError, ValueError) as error:
        parser.exit(1, f"review-thin: {error}\n")


if __name__ == "__main__":
    main()
