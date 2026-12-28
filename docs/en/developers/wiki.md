# Editing the bilingual Wiki

Edit Markdown in the main repository and send a pull request. The [catalog](../../catalog.py) pairs each English source with its Russian translation and defines stable Wiki names. Original README files, platform guides and Istio notes remain in their component directories. Other sources live in `docs/en` and `docs/ru`.

## Add a topic

1. Choose `users`, `developers` or `learn`. Give each language a Markdown file with one opening `#` heading. For a component with an existing README, reuse it as one side of the pair.
2. Register a unique topic in [catalog.py](../../catalog.py) and link it from both section indexes. Use relative Markdown links to existing repository files. A link to a registered guide follows the reader's language. Other links open files or directories on GitHub.
3. Check both versions below. Missing sources and broken internal links fail validation. A change to just one side of a pair produces a translation review warning in CI.

## Preview without publishing

Use Python 3.10+, Bash and Git in the repository root. The publication test runs only against temporary local repositories. The preview contains absolute links to the live Wiki. Inspect the generated Markdown locally.

```sh
python3 -B -m unittest discover -s docs -p 'test_*.py'
bash docs/test_publish.sh
python3 -B docs/wiki.py --output "$(mktemp -d)"
```

The [workflow](../../../.github/workflows/wiki.yml) checks pull requests with read access. Only the publication job on `main` can write. It commits changes to the default branch of the separate wiki repository and skips an identical build. To retry, run **Documentation wiki** on `main` in Actions.

## First publication and recovery

Enable Wikis in the repository settings and save an initial [Home page](https://github.com/karma-git/quiet-llama/wiki/_new) containing only `Quiet Llama`. This initializes GitHub's Wiki storage. [GitHub's guide](https://docs.github.com/en/communities/documenting-your-project-with-wikis/adding-or-editing-wiki-pages) explains the initial setup.

The generator owns Home, the sidebar and the catalog pages. Unrelated pages are left alone. If a generated page has been edited on GitHub, publication stops. Preserve the edits in the source files, restore the last generated version from Wiki history and rerun the workflow. Use a revert in the main repository to roll back a published change.
