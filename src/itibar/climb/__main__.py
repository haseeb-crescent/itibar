import argparse

from itibar.climb.census import run

parser = argparse.ArgumentParser()
parser.add_argument("--fixture", action="store_true")
run(parser.parse_args().fixture)
