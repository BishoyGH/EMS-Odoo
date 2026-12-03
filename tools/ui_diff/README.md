# UI capture and structure diff

Captures every EMS screen at a fixed 1920x990 viewport and dumps each screen's structure
(list columns, form labels, notebook tabs, buttons) to `structure.json`, so two runs can be
compared screen by screen. Default Odoo theme only; there is no colour override.

```bash
# Odoo running on :8069, database "ems", admin/admin
NODE_PATH=$(npm root -g) node tools/ui_diff/capture.js /tmp/ui_now
python3 tools/ui_diff/diff.py /tmp/ui_before /tmp/ui_now     # pixel % + structure changes
```

Add screens in `screens.json` (`action` is the action xmlid). The exe reference images live in
the project files; the exe is a desktop app, so the comparison is structural (columns, order, labels),
not pixel against the exe.
