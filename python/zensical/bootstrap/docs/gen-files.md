---
icon: lucide/files
---

# Generated files

Zensical includes a `gen-files` plugin compatible with `mkdocs-gen-files`.
Enable it with the same `mkdocs.yml` syntax:

``` yaml
plugins:
  - gen-files:
      scripts:
        - scripts/gen_pages.py
```

Scripts run before Markdown files are collected. They can create virtual files
with the `zensical_gen_files` Python API:

``` python
import zensical_gen_files as gen_files

with gen_files.open("reference/api.md", "w") as fd:
    print("# API", file=fd)

gen_files.set_edit_path("reference/api.md", "src/api.py")
```

The API mirrors the commonly used `mkdocs_gen_files` surface, including
`open`, `set_edit_path`, and `Nav.build_literate_nav`. For scripts shared with
MkDocs, import the Zensical module under the familiar alias:

``` python
import zensical_gen_files as mkdocs_gen_files
```
