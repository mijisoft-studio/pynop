# Releasing pynop-cli

Use the standalone main branch. The beast branch belongs to a separate distribution.

## One-time setup

1. Create the GitHub environment `pypi` in repository settings. Restrict deployment to release tags matching `v*` and enable reviewer approval when available.
2. In [PyPI publishing settings](https://pypi.org/manage/project/pynop-cli/settings/publishing/), add a GitHub trusted publisher with owner `mijisoft-studio`, repository `pynop`, workflow filename `publish.yml` and environment `pypi`. No long-lived upload token is needed.

## Release checklist

1. Compare the public API with the previous PyPI wheel, especially any consumers of pynop.core. Update the version in src/pynop/__init__.py and document migration steps in CHANGELOG.md.
2. Review the pull request checks. Test the wheel in a fresh virtual environment with a read-only staging DSN. Run ping, list and a known SKU lookup.
3. Merge to main. Create a stable GitHub Release from the reviewed commit with a tag matching the version, for example `v0.2.0`. Publishing the release initiates the upload.
4. Review the Actions run and approve the environment if required. The workflow verifies the tag, checks the distributions and publishes the tested artifacts.
5. Install the exact version from PyPI in a new environment and confirm `nopcommerce --version`. If upload fails, check PyPI for partially published files before retrying. Never reuse a published filename.
