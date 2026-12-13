# App screen patches

The Android app's screens are bundled: `MainActivity` loads `http://app.local/index.html`,
which the APK serves from `assets/index.html`. A change to a screen therefore reaches the
phone only through a rebuild, and the source of truth for a screen is the build tree's
`app/src/main/assets/index.html`, not this directory.

These files exist so a change is durable and reviewable between rebuilds, and so the next
person can see exactly what was changed without diffing two 1.1 MB files.

- `index-407-compliance-findings.diff` - adds the findings section to the compliance view.
  The view rendered counts, register, rules, risks, sources and platforms, and had no code
  that read the `findings` array at all, so six findings published in compliance.json
  (two of them open) were invisible on the screen. Applied to the 2.10.10 / 407 build source.
