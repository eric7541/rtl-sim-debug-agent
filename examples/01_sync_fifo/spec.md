# sync_fifo — design intent

Synchronous FIFO, `DEPTH` entries of `WIDTH` bits, single clock, active-low async reset.

- A write is accepted in a cycle where `wr_en && !full`.
- A read is accepted in a cycle where `rd_en && !empty`; the popped word appears on
  `rd_data` in the next cycle together with `rd_valid = 1`.
- `full` is high exactly when the FIFO holds `DEPTH` words, `empty` exactly when it holds 0.
- A simultaneous accepted read and write leaves the occupancy unchanged.
- Words come out in the order they were written; no word is lost or duplicated.
