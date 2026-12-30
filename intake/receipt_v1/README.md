# Historical receipt inputs

These UTF-8 text fixtures reproduce receipts issued up through commit
`43d3d90d3a9eb72f7fff579fe01951d5056fd3fd`. They contain public project
source only. The server reads them as data and never serves or executes them.
Leave them unchanged when editing the website.

Each file comes from `intake/static/<name>.js` at that release, with three exceptions.

* `provisions_before_autosave.txt` comes from `intake/static/provisions.js` at
  `bfcaa086b9a7b748131bc75f401240e4adbafb43`.
* `automatic.txt` and `ruling_ai.txt` come from the corresponding Python files
  in `intake/`. The local discovery index included both files in its keys.
  The exact transition in this release preserves those keys.

The original format included the full text in each comparison. A file checksum
alone cannot reproduce it. Keeping these inputs with the server allows a
backup to skip releases and still validate each stored proposal against its
original evidence, program and results.
