#!/usr/bin/env python3
"""List GitHub repos linked from readme.md that are archived, moved or gone.

Uses the GraphQL API in batches, so ~700 repos cost only a handful of requests.
Writes a Markdown report to stdout. Needs GITHUB_TOKEN in the environment.
"""

import json
import os
import re
import sys
import urllib.request

README = sys.argv[1] if len(sys.argv) > 1 else "readme.md"
BATCH = 50
LINK = re.compile(r"\]\(https://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?(?:[/#?][^)]*)?\)")


def linked_repos(path):
	seen = {}
	with open(path, encoding="utf-8") as f:
		for line_no, line in enumerate(f, 1):
			for owner, name in LINK.findall(line):
				if owner.lower() in ("sponsors", "topics", "orgs"):
					continue
				seen.setdefault(f"{owner}/{name}", line_no)
	return seen


def query(token, repos):
	parts = []
	for i, full in enumerate(repos):
		owner, name = full.split("/")
		parts.append(
			f'r{i}: repository(owner: {json.dumps(owner)}, name: {json.dumps(name)}) '
			"{ nameWithOwner isArchived }"
		)
	body = json.dumps({"query": "query {" + " ".join(parts) + "}"}).encode()
	req = urllib.request.Request(
		"https://api.github.com/graphql",
		data=body,
		headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
	)
	with urllib.request.urlopen(req, timeout=60) as res:
		# Missing repos come back as null data plus NOT_FOUND errors; that is expected.
		return json.load(res).get("data") or {}


def main():
	token = os.environ.get("GITHUB_TOKEN")
	if not token:
		sys.exit("GITHUB_TOKEN is not set")

	repos = linked_repos(README)
	names = list(repos)
	archived, missing, moved = [], [], []

	for start in range(0, len(names), BATCH):
		chunk = names[start:start + BATCH]
		data = query(token, chunk)
		for i, full in enumerate(chunk):
			info = data.get(f"r{i}")
			line = repos[full]
			if info is None:
				missing.append((full, line))
			elif info["isArchived"]:
				archived.append((full, line))
			elif info["nameWithOwner"].lower() != full.lower():
				moved.append((full, line, info["nameWithOwner"]))

	print(f"Checked {len(names)} GitHub repositories linked from `{README}`.\n")
	if archived:
		print(f"### Archived ({len(archived)})\n")
		for full, line in archived:
			print(f"- [ ] [{full}](https://github.com/{full}) (line {line})")
		print()
	if missing:
		print(f"### Not found ({len(missing)})\n")
		for full, line in missing:
			print(f"- [ ] [{full}](https://github.com/{full}) (line {line})")
		print()
	if moved:
		print(f"### Renamed or moved ({len(moved)})\n")
		for full, line, new in moved:
			print(f"- [ ] {full} → [{new}](https://github.com/{new}) (line {line})")
		print()
	if not (archived or missing or moved):
		print("All linked repositories are active. 🎉")

	with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as out:
		out.write(f"problems={len(archived) + len(missing) + len(moved)}\n")


if __name__ == "__main__":
	main()
