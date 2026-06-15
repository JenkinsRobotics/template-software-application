# middleware/ — the hardware / integration glue

Drivers, device toolboxes, and per-board packages that a hardware node
drives. The split: a `nodes/hardware/` node decides **what** to do;
middleware knows **how** to talk to the metal (serial, GPIO, a vendor
SDK, an external service). Recommended shape (JROS's):

```
middleware/
  packages/<board>/    per-device package (e.g. topology.yaml + driver)
```

A node imports from here: `from middleware.packages.jp01 import topology`.

> Optional. Delete this folder if your app has no hardware or external
> integrations.
