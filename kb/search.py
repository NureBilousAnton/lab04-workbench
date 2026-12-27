import argparse

from .tools import build_tools


def main() -> None:
    parser = argparse.ArgumentParser(description="Пошук у базі знань без агента")
    parser.add_argument("query")
    parser.add_argument("--tag")
    parser.add_argument("-k", type=int, default=6)
    args = parser.parse_args()

    tools = build_tools()
    for hit in tools.store.search(args.query, args.k, args.tag):
        mark = "+" if hit.distance <= tools.max_distance else "-"
        print(f"{mark} {hit.distance:.3f} {hit.path} # {hit.heading}")


if __name__ == "__main__":
    main()
