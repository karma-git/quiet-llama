# Editing the Wiki

Edit the English Markdown files in the main repository and open a pull request. The **Source** link on each published page leads to its file. Readers who prefer another language can use their browser's page translation feature.

## Add a topic

1. Choose [Users](../users/index.md), [Developers](index.md) or [Learn](../learn/index.md). Reuse an existing component README or guide when possible. Start each page with a single `#` heading.
2. Register its path in [catalog.py](../catalog.py). Each topic key becomes its Wiki address. Keep keys stable when moving files.
3. Link the new page from its section index using a relative Markdown link. The generator converts links to registered guides into Wiki links. Other local links open files or directories in the repository.
4. Run the checks below. They catch missing files, duplicate names, broken internal links and pages that readers cannot reach from [Home](../README.md).

The [Home page](../README.md) contains the guide directory and quick links. The sidebar follows the section order in the catalog. For Istio chapters, the catalog also defines the reading order.

## Preview without publishing

Use Python 3.10+, Bash and Git in the repository root. The publication test runs against temporary local repositories. Inspect the generated Markdown in the preview directory. Links in the preview point to the live Wiki.

```sh
python3 -B -m unittest discover -s docs -p 'test_*.py'
bash docs/test_publish.sh
python3 -B docs/wiki.py --output "$(mktemp -d)"
```

## Publish and recover

The [Documentation wiki workflow](../../.github/workflows/wiki.yml) checks pull requests with read access. After a push to `main`, the publication job writes changed pages to the separate Wiki repository. An identical build creates no commit. To retry, run **Documentation wiki** on `main` in Actions.

The generator manages Home, the sidebar and the catalog pages. If you remove a page from the catalog, the next sync removes its unmodified generated copy. Unrelated pages stay in place. A manual edit to a managed page stops publication. Preserve the edit in the main repository, restore the last generated version from Wiki history and rerun the workflow. To roll back a publication, revert the corresponding change in the main repository.

For a new Wiki, enable Wikis in the repository settings and save an initial [Home page](https://github.com/karma-git/quiet-llama/wiki/_new) containing only `Quiet Llama`. This initializes GitHub's Wiki storage. See [GitHub's setup guide](https://docs.github.com/en/communities/documenting-your-project-with-wikis/adding-or-editing-wiki-pages).
