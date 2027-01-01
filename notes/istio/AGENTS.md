# Working on the Istio notes

These are personal notes from Linux Foundation LFS245, Istio Service Mesh Essentials. The Linux Foundation retains copyright in the original course materials.

## Sources

- Keep one chapter per Markdown file in `notes/`. List the chapters in [README.md](README.md).
- Put each independent lab in `labs/N-slug/` with its own README, Helmfile and manifests. Base labs on public documentation such as istio.io.
- The [learning guide](../../docs/learn/index.md) links to the notes and labs. The Wiki publishes them from these files.

## Writing

- Write in English and explain concepts in your own words.
- Leave course lab PDFs, knowledge checks and exam questions on the course portal. Mention them only where needed for context.
- Draw original diagrams in fenced `mermaid` blocks.
- Use Markdown compatible with GitHub Wiki and Obsidian. Separate lists from surrounding paragraphs with blank lines.

## Validation

Register new pages in [the catalog](../../docs/catalog.py), link them from the chapter list or the learning guide and run `python3 -B docs/wiki.py` from the repository root.
