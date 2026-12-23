<a href="https://memlyze.rar.md"><picture><source media="(max-width: 600px) and (prefers-reduced-motion: reduce)" srcset="assets/banner-phone-still.jpg"><source media="(prefers-reduced-motion: reduce)" srcset="assets/banner-still.jpg"><source media="(max-width: 600px)" srcset="assets/banner-phone.svg"><img src="assets/banner.svg" width="100%" alt="Memlyze, sewn in blue thread on linen. Under it are five colours of thread, one for each line of code. The red one only gets thicker, and its loose ends pour off the edge of the cloth."></picture></a>

Memlyze runs your Python program, watches its memory the whole way through, and draws what it saw as thread on linen.

Every row is one line of your code. The more memory that line holds, the more threads it gets. When your code lets go of something, the thread is cut. Whatever was never let go hangs off the edge at the end, and a red row that only gets thicker is what a leak looks like.

**[See one at memlyze.rar.md](https://memlyze.rar.md)**

## Use it

You need Python 3.12 or newer. Nothing else gets installed.

```
pip install git+https://github.com/rar-file/MemLyze
memlyze your_program.py
```

Your program runs as usual, with its own options after its name. When it ends, the picture opens in your browser. To try it on a program with a leak in it, download [`examples/shop.py`](examples/shop.py) and run `memlyze shop.py`.

![The page Memlyze makes. The name shop.py is stitched at the top. Under it, five rows of thread, one for each line of code. The red one, line 24, only grows.](assets/page.jpg)

You also get the same thing as text:

```
shop.py ran for 5.8 s and held 11.6 MB at most.
1 line only grew. That is what a leak looks like.

                 at most  at the end  line        code
  only grew       5.3 MB      5.3 MB  shop.py:24  history.append(bytearray(15_500))
  came and went   3.7 MB     0 bytes  shop.py:30  pages.append(bytearray(72_000))
  stayed          2.4 MB      2.4 MB  shop.py:7   catalogue = [bytes(9_000) for _ in range(260)]
  came and went   2.3 MB      1.8 MB  shop.py:16  thumbnails[item] = bytearray(26_000)
  came and went   2.2 MB      769 KB  shop.py:21  baskets.append(bytearray(48_000))
```

| Command | What it does |
|---|---|
| `memlyze program.py` | run it, record it, open the picture |
| `memlyze -m package.module` | the same for a module |
| `memlyze show program.mlyze` | open the picture of an old recording |
| `memlyze report program.mlyze` | print it as text, or add `--json` for scripts |
| `memlyze --help` | everything else |

On the page, point anywhere to see how much each line held at that moment. Click a row to see the code around it.

## Only part of a program

```python
import memlyze

with memlyze.recording("import.mlyze"):
    load_customers()
    memlyze.mark("customers loaded")   # a named point on the timeline
    load_orders()
```

## Good to know

**Your program gets slower while it is recorded.** Python has to note where every single object was made. Measured on Python 3.14:

| What the program does | Normally | Recorded |
|---|---|---|
| Mostly waits (the shop example) | 5.6 s | 5.7 s |
| Counts and hashes | 0.9 s | 2.8 s |
| Makes a million small objects as fast as it can | 0.2 s | 3.2 s |
| Writes and reads a lot of JSON | 0.2 s | 3.8 s |

So use it to find a leak, not on a server that is busy with real visitors.

**The blame goes to your code.** If a library makes something because you called it, it is counted on your line, not on a line deep inside the library.

**"Only grew" is a hint, not a verdict.** A program that collects results until the end looks the same as one that leaks. You know which of the two yours is.

**What it cannot see:** memory that C code takes without telling Python, and other processes your program starts.

**The page is one file that works offline.** It contains the lines of your code around each row, so look at it before you send it to someone.

## Working on Memlyze

```
git clone https://github.com/rar-file/MemLyze && cd MemLyze
python -m unittest discover -s tests
```

`recorder.py` watches, `reading.py` decides what each line did, and `page/cloth.js` draws the cloth. There are no dependencies and nothing to build.

MIT license. The fonts in `memlyze/page` have [their own](memlyze/page/OFL.txt).
