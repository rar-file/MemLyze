"""A small shop that remembers every order, and never forgets one. Line 24 is the leak."""

import math
import random
import time

catalogue = [bytes(9_000) for _ in range(260)]
thumbnails = {}
baskets = []
history = []


def show(item):
    if len(thumbnails) == 90:
        thumbnails.clear()
    thumbnails[item] = bytearray(26_000)


def order(customers):
    while len(baskets) < customers:
        baskets.append(bytearray(48_000))
    while len(baskets) > customers:
        baskets.pop()
    history.append(bytearray(15_500))


def report():
    pages = []
    while len(pages) < 60:
        pages.append(bytearray(72_000))
        time.sleep(0.007)
    while pages:
        pages.pop()
        time.sleep(0.005)


def main():
    for n in range(340):
        show(n)
        order(int(24 + 18 * math.sin(n / 21) + random.random() * 5))
        if n == 190:
            report()
        time.sleep(0.014)


if __name__ == "__main__":
    main()
