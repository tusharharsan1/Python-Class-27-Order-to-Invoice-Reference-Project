import json
import sys
import urllib.request

SEARCH = "http://localhost:8000/api/v1/products/search"

for sort_by in ("price", "stock"):
    for size in map(int, sys.argv[1:]):
        seen, repeated, page = set(), 0, 0
        while True:
            with urllib.request.urlopen(f"{SEARCH}?sort_by={sort_by}&page={page}&size={size}") as reply:
                answer = json.load(reply)
            for product in answer["items"]:
                repeated += product["id"] in seen
                seen.add(product["id"])
            page += 1
            if page >= answer["total_pages"]:
                break
        print(f"sort by {sort_by}, size {size}: {len(seen)} different products seen, "
              f"{repeated} shown twice, {answer['total'] - len(seen)} never shown")
