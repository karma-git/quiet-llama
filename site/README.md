# Quiet Llama documentation

The shared site uses Quartz v4.5.2, as in [ekphrasis](https://github.com/karma-git/ekphrasis).

From the repository root, with Node.js 22, npm, Git, and Python 3.9 or newer:

```sh
bash site/build.sh
```

For a local preview with the same URLs as GitHub Pages:

```sh
cd site/.quartz
node quartz/bootstrap-cli.mjs build --directory ../.content --output ../public --serve --baseDir /quiet-llama --port 8000
```

Open <http://localhost:8000/quiet-llama/>. The build stages Markdown in `.content/`, checks out the pinned Quartz version in `.quartz/`, and writes to `public/`.

Edit the original Markdown under `notes/istio/` and in the two plugin directories. The build includes the numbered Istio chapters, the k3d lab guide, and both plugin READMEs. Links to files such as Helm values and licenses point to GitHub. To add another section, update `scripts/prepare_content.py` and `content/index.md`.

GitHub Actions verifies the docs in pull requests and publishes from `main` to <https://karma-git.github.io/quiet-llama/>. GitHub Pages must use GitHub Actions as its source.
