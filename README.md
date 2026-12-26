# EXR Channel Contract

A dependency-free, read-only preflight for **declared channel layout** in
single-part scanline OpenEXR files. Given an independently approved EXR,
compare each explicitly named delivery file to its channel header. This
checks exact case-sensitive full names, pixel type (UINT/HALF/FLOAT), sampling
factors and pLinear, without decoding pixels. A missing compositing pass or
an unexpected precision change can be detected before inspecting imagery.

## Run

Python 3.10+ standard library only:

```sh
python3 exr_channel_contract.py approved.exr delivery.1001.exr delivery.1002.exr
python3 -m unittest -v
```

JSON prints the approved channel descriptors and per-file missing, extra and
changed records. Order of channel entries and unrelated header attributes
do not affect the comparison. Exit 0 means the inspected contract matches,
1 means a difference, 2 means unreadable, malformed or unsupported contract
input (takes priority over mismatches). CLI syntax errors also exit 2.

## Boundaries

Only version 2 single-part **scanline** headers are supported, including
long channel names. Tiled, deep, multipart and unknown flag variants are
rejected. UTF-8 channel names only. The header read is bounded to 16 MiB.
Repeated attributes or channel names, truncated fields, malformed channel
descriptors and empty channel lists are rejected. The reference must itself
have an interpretable channel list; it is the caller's responsibility to
approve a correct schema, not just the first frame found on disk.

This is **not a full OpenEXR validator**: image dimensions, complete required
header attributes, chunk offset table, pixel data, Cryptomatte manifests,
image integrity, actual channel value quality, naming semantics and reader
compatibility are outside the contract. A file containing only a matching
header can pass. It does not discover sequences, check missing frames, repair
files, open textures, or certify delivery to Blender/Fusion/Nuke. Use
OpenEXR's exrcheck or an appropriate decoder and separate sequence inventory
for those jobs. Input files are never modified.

## Evidence

Reported user needs:
- [Missing multilayer passes](https://www.reddit.com/r/blenderhelp/comments/xxiujh)
- [Multilayer EXR passes not visible in Resolve/Fusion](https://www.reddit.com/r/blenderhelp/comments/1i8y40w/)

These motivate checking what is declared, not a claim to diagnose or solve
either user's application issue.

Format: [OpenEXR File Layout](https://openexr.com/en/latest/OpenEXRFileLayout.html).
OpenEXR's [tools](https://openexr.com/en/latest/tools.html) offer exrheader
and exrcheck. [AOVGuard](https://github.com/Joshmedinag/AOVGuard) includes
much broader AOV/sequence validation, channel diagnostics and report
comparison. This narrower, separately implemented gate has no third-party
dependencies, no pixel analysis, and compares exact header descriptors
against an approved EXR. It is not a claim to replace those tools or invent
channel validation.

## Reproduce

The 12 Python tests use intentionally header-only binary fixtures to test
the declared-contract parser, including missing/extra, precision and
sampling/pLinear drift, name case, invalid flags, duplicate names and
malformed/truncated data. They do not assert pixel validity.

Native optional verification, in an isolated Blender factory scene:

```sh
blender -b -t 2 --factory-startup --disable-autoexec --python-exit-code 2 --python blender_probe.py
```

Blender 4.3.2 on Linux generated four 16x16 one-sample Cycles CPU ZIP
multilayer EXRs. Same header passed; disabling Normal pass removed exactly
three channels; changing color depth from FLOAT to HALF changed exactly
four Combined channels in the observed fixture, leaving Depth and Normal
FLOAT. The probe checks semantic outcomes from the actual generated files.
Python 3.12.16 tested; no Windows, macOS, Nuke, Fusion or other interoperability
verification. The probe creates temporary fixture images; the CLI only reads.

MIT licensed.
